"""Testes automatizados das rotas da API FastAPI e da camada de persistência."""

import tempfile
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.main import app, obter_repositorio
from api.setup_banco import (
    ARQUIVO_SQL,
    extrair_comandos_tabelas,
    preparar_estrutura_banco,
)
from repositorios import (
    ErroBanco,
    ErroConflitoNegocio,
    ErroRecursoNaoEncontrado,
    RepositorioMySQL,
)
from rodar_api import ler_arquivo_env, salvar_arquivo_env


class RepositorioEmMemoriaParaTestes:
    """Stub stateful com o mesmo contrato de RepositorioMySQL para testar a API."""

    def __init__(self):
        self.falhar_banco = False
        self.pendencias: list[str] = []
        self.categorias = [
            {"id": 1, "nome": "Salgados", "descricao": "Fritos na hora", "ativo": True},
            {"id": 2, "nome": "Bebidas", "descricao": "Geladas", "ativo": False},
        ]
        self.produtos = [
            {
                "id": 1,
                "nome": "Coxinha de Frango",
                "descricao": "Massa tradicional",
                "ativo": True,
                "categoria_id": 1,
                "categoria_nome": "Salgados",
                "categoria_ativo": True,
                "para_fritura": True,
                "disponivel_para_venda": True,
            },
            {
                "id": 2,
                "nome": "Kibe",
                "descricao": "Carne temperada",
                "ativo": True,
                "categoria_id": 1,
                "categoria_nome": "Salgados",
                "categoria_ativo": True,
                "para_fritura": True,
                "disponivel_para_venda": True,
            },
            {
                "id": 3,
                "nome": "Refrigerante",
                "descricao": "Lata",
                "ativo": True,
                "categoria_id": 2,
                "categoria_nome": "Bebidas",
                "categoria_ativo": False,
                "para_fritura": False,
                "disponivel_para_venda": False,
            },
        ]
        self.opcoes = {
            1: {
                "id": 1,
                "produto_id": 1,
                "nome_produto": "Coxinha de Frango",
                "descricao_produto": "Massa tradicional",
                "categoria_id": 1,
                "categoria_nome": "Salgados",
                "unidades_por_pacote": 25,
                "preco": Decimal("22.50"),
                "ativo": True,
                "disponivel_para_venda": True,
                "estoque_total": 5,
                "estoque_reservado": 0,
            },
            2: {
                "id": 2,
                "produto_id": 2,
                "nome_produto": "Kibe",
                "descricao_produto": "Carne temperada",
                "categoria_id": 1,
                "categoria_nome": "Salgados",
                "unidades_por_pacote": 25,
                "preco": Decimal("25.00"),
                "ativo": False,
                "disponivel_para_venda": False,
                "estoque_total": 3,
                "estoque_reservado": 0,
            },
        }
        self.combos = [
            {
                "id": 1,
                "nome": "Combo 20",
                "quantidade": 20,
                "preco": Decimal("14.00"),
                "descricao": "Escolha seus salgados",
                "ativo": True,
            }
        ]
        self.unidades_fritura = {
            1: {
                "produto_id": 1,
                "nome_produto": "Coxinha de Frango",
                "categoria_id": 1,
                "categoria_nome": "Salgados",
                "ativo": True,
                "disponivel_para_venda": True,
                "quantidade_total": 25,
                "quantidade_reservada": 0,
            }
        }
        self.pedidos: dict[int, dict] = {}
        self.movimentacoes: list[dict] = []
        self._prox_pedido = 1
        self._prox_item = 1
        self._prox_mov = 1

    def verificar_saude(self):
        if self.falhar_banco:
            raise ErroBanco("Falha na conexão MySQL (2003).")
        return {
            "conectado": True,
            "nome": "faz_pedido",
            "tabelas_ok": len(self.pendencias) == 0,
            "total_tabelas": 13,
            "pendencias": list(self.pendencias),
        }

    def listar_categorias(self, somente_ativas=False):
        if somente_ativas:
            return [c for c in self.categorias if c["ativo"]]
        return list(self.categorias)

    def listar_produtos(self, categoria_id=None, somente_ativos=False, para_fritura=None):
        itens = list(self.produtos)
        if categoria_id is not None:
            itens = [p for p in itens if p["categoria_id"] == categoria_id]
        if somente_ativos:
            itens = [p for p in itens if p["disponivel_para_venda"]]
        if para_fritura is not None:
            itens = [p for p in itens if p["para_fritura"] is para_fritura]
        return itens

    def _formatar_opcao(self, raw):
        disponivel_qtd = max(0, raw["estoque_total"] - raw["estoque_reservado"])
        return {
            **raw,
            "estoque_disponivel": disponivel_qtd,
            "disponivel": raw["disponivel_para_venda"] and disponivel_qtd > 0,
        }

    def listar_opcoes_pacote(
        self, produto_id=None, categoria_id=None, somente_ativos=False, somente_disponiveis=False
    ):
        itens = [self._formatar_opcao(op) for op in self.opcoes.values()]
        if produto_id is not None:
            itens = [o for o in itens if o["produto_id"] == produto_id]
        if categoria_id is not None:
            itens = [o for o in itens if o["categoria_id"] == categoria_id]
        if somente_ativos:
            itens = [o for o in itens if o["disponivel_para_venda"]]
        if somente_disponiveis:
            itens = [o for o in itens if o["disponivel"]]
        return itens

    def listar_combos(self, somente_ativos=False):
        if somente_ativos:
            return [c for c in self.combos if c["ativo"]]
        return list(self.combos)

    def consultar_estoque(self, produto_id=None, somente_ativos=False):
        opcoes = self.listar_opcoes_pacote(produto_id=produto_id, somente_ativos=somente_ativos)
        pacotes = [
            {
                "opcao_pacote_id": o["id"],
                "produto_id": o["produto_id"],
                "nome_produto": o["nome_produto"],
                "categoria_id": o["categoria_id"],
                "categoria_nome": o["categoria_nome"],
                "unidades_por_pacote": o["unidades_por_pacote"],
                "preco": o["preco"],
                "ativo": o["ativo"],
                "disponivel_para_venda": o["disponivel_para_venda"],
                "quantidade_total": o["estoque_total"],
                "quantidade_reservada": o["estoque_reservado"],
                "quantidade_disponivel": o["estoque_disponivel"],
            }
            for o in opcoes
        ]
        unidades = []
        for u in self.unidades_fritura.values():
            if produto_id is not None and u["produto_id"] != produto_id:
                continue
            if somente_ativos and not u["disponivel_para_venda"]:
                continue
            unidades.append({
                **u,
                "quantidade_disponivel": max(0, u["quantidade_total"] - u["quantidade_reservada"]),
            })
        return {"pacotes": pacotes, "unidades_fritura": unidades}

    def registrar_entrada_estoque(self, opcao_pacote_id, quantidade, motivo=""):
        if opcao_pacote_id not in self.opcoes:
            raise ErroRecursoNaoEncontrado(f"Opção de pacote {opcao_pacote_id} não encontrada")
        op = self.opcoes[opcao_pacote_id]
        op["estoque_total"] += quantidade
        motivo_final = motivo.strip() or "Entrada de pacotes"
        self.movimentacoes.insert(0, {
            "id": self._prox_mov,
            "data_hora": datetime(2026, 12, 19, 23, 30, 0),
            "tipo": "entrada_pacotes",
            "produto_id": op["produto_id"],
            "nome_produto": op["nome_produto"],
            "opcao_pacote_id": opcao_pacote_id,
            "variacao_pacotes": quantidade,
            "variacao_unidades": 0,
            "motivo": motivo_final,
            "pedido_id": None,
        })
        self._prox_mov += 1
        return {
            "opcao_pacote_id": opcao_pacote_id,
            "produto_id": op["produto_id"],
            "nome_produto": op["nome_produto"],
            "unidades_por_pacote": op["unidades_por_pacote"],
            "quantidade_adicionada": quantidade,
            "quantidade_total": op["estoque_total"],
            "quantidade_reservada": op["estoque_reservado"],
            "quantidade_disponivel": op["estoque_total"] - op["estoque_reservado"],
            "motivo": motivo_final,
        }

    def ajustar_estoque_pacotes(self, opcao_pacote_id, quantidade, motivo):
        if opcao_pacote_id not in self.opcoes:
            raise ErroRecursoNaoEncontrado(f"Opção de pacote {opcao_pacote_id} não encontrada")
        op = self.opcoes[opcao_pacote_id]
        novo = op["estoque_total"] + quantidade
        if novo < 0:
            raise ErroConflitoNegocio("O ajuste não pode deixar o estoque negativo")
        if novo < op["estoque_reservado"]:
            raise ErroConflitoNegocio(
                "O ajuste não pode reduzir o estoque abaixo dos pacotes reservados"
            )
        op["estoque_total"] = novo
        return {
            "opcao_pacote_id": opcao_pacote_id,
            "produto_id": op["produto_id"],
            "nome_produto": op["nome_produto"],
            "unidades_por_pacote": op["unidades_por_pacote"],
            "variacao_pacotes": quantidade,
            "quantidade_total": novo,
            "quantidade_reservada": op["estoque_reservado"],
            "quantidade_disponivel": novo - op["estoque_reservado"],
            "motivo": motivo,
        }

    def abrir_pacote_estoque(self, opcao_pacote_id):
        if opcao_pacote_id not in self.opcoes:
            raise ErroRecursoNaoEncontrado(f"Opção de pacote {opcao_pacote_id} não encontrada")
        op = self.opcoes[opcao_pacote_id]
        if op["estoque_total"] - op["estoque_reservado"] < 1:
            raise ErroConflitoNegocio("Não há pacote fechado disponível para abertura")
        op["estoque_total"] -= 1
        unidade = self.unidades_fritura[op["produto_id"]]
        unidade["quantidade_total"] += op["unidades_por_pacote"]
        return {
            "opcao_pacote_id": opcao_pacote_id,
            "produto_id": op["produto_id"],
            "nome_produto": op["nome_produto"],
            "unidades_adicionadas": op["unidades_por_pacote"],
            "pacotes_restantes": op["estoque_total"],
            "unidades_fritura_total": unidade["quantidade_total"],
        }

    def listar_movimentacoes_estoque(self, limite=50, opcao_pacote_id=None, produto_id=None):
        itens = list(self.movimentacoes)
        if opcao_pacote_id is not None:
            itens = [m for m in itens if m["opcao_pacote_id"] == opcao_pacote_id]
        if produto_id is not None:
            itens = [m for m in itens if m["produto_id"] == produto_id]
        return itens[:limite]

    def criar_pedido(self, itens_pacote, observacao="", itens_combo=None):
        necessarios: dict[int, int] = {}
        for item in itens_pacote:
            op_id = item["opcao_pacote_id"]
            if op_id not in self.opcoes:
                raise ErroRecursoNaoEncontrado(f"Opção de pacote {op_id} não encontrada")
            op = self.opcoes[op_id]
            if not op["disponivel_para_venda"]:
                raise ErroConflitoNegocio("O produto ou a opção de pacote está desativado")
            necessarios[op_id] = necessarios.get(op_id, 0) + item["quantidade"]

        for op_id, qtd in necessarios.items():
            op = self.opcoes[op_id]
            if qtd > op["estoque_total"] - op["estoque_reservado"]:
                raise ErroConflitoNegocio("Pacotes disponíveis insuficientes para o pedido")

        for op_id, qtd in necessarios.items():
            self.opcoes[op_id]["estoque_reservado"] += qtd

        itens_salvos = []
        total = Decimal("0.00")
        for item in itens_pacote:
            op = self.opcoes[item["opcao_pacote_id"]]
            subtotal = op["preco"] * item["quantidade"]
            total += subtotal
            itens_salvos.append({
                "id": self._prox_item,
                "opcao_pacote_id": op["id"],
                "nome_produto": op["nome_produto"],
                "unidades_por_pacote": op["unidades_por_pacote"],
                "quantidade_pacotes": item["quantidade"],
                "preco_unitario": op["preco"],
                "subtotal": subtotal,
                "reserva_situacao": "ativa",
            })
            self._prox_item += 1

        pedido = {
            "id": self._prox_pedido,
            "data_hora": datetime(2026, 12, 19, 23, 35, 0),
            "situacao": "aguardando aceite",
            "valor_total": total,
            "observacao": observacao.strip(),
            "itens_pacote": itens_salvos,
            "itens_combo": [],
        }
        self.pedidos[self._prox_pedido] = pedido
        self._prox_pedido += 1
        return pedido

    def listar_pedidos(self, situacao=None):
        lista = list(reversed(self.pedidos.values()))
        if situacao:
            lista = [p for p in lista if p["situacao"] == situacao]
        return lista

    def consultar_pedido(self, pedido_id):
        if pedido_id not in self.pedidos:
            raise ErroRecursoNaoEncontrado(f"Pedido {pedido_id} não encontrado")
        return self.pedidos[pedido_id]

    def aceitar_pedido(self, pedido_id):
        pedido = self.consultar_pedido(pedido_id)
        if pedido["situacao"] != "aguardando aceite":
            raise ErroConflitoNegocio("O pedido não está aguardando aceite")
        for item in pedido["itens_pacote"]:
            op = self.opcoes[item["opcao_pacote_id"]]
            op["estoque_reservado"] -= item["quantidade_pacotes"]
            op["estoque_total"] -= item["quantidade_pacotes"]
            item["reserva_situacao"] = "confirmada"
        pedido["situacao"] = "aceito"
        return pedido

    def cancelar_pedido(
        self, pedido_id, retornar_itens_pacote_ids=None, retornar_itens_combo_ids=None
    ):
        pedido = self.consultar_pedido(pedido_id)
        if pedido["situacao"] == "cancelado":
            raise ErroConflitoNegocio("O pedido já está cancelado")
        if pedido["situacao"] == "aguardando aceite":
            for item in pedido["itens_pacote"]:
                op = self.opcoes[item["opcao_pacote_id"]]
                op["estoque_reservado"] -= item["quantidade_pacotes"]
                item["reserva_situacao"] = "liberada"
            pedido["situacao"] = "cancelado"
            return pedido
        if retornar_itens_pacote_ids is None and retornar_itens_combo_ids is None:
            raise ErroConflitoNegocio("Somente pedidos aguardando aceite podem ser cancelados")
        itens_map = {item["id"]: item for item in pedido["itens_pacote"]}
        for item_id in retornar_itens_pacote_ids or []:
            if item_id not in itens_map:
                raise ValueError(f"Item de pacote {item_id} não pertence ao pedido {pedido_id}")
            item = itens_map[item_id]
            self.opcoes[item["opcao_pacote_id"]]["estoque_total"] += item["quantidade_pacotes"]
        pedido["situacao"] = "cancelado"
        return pedido


class TesteRotasAPI(unittest.TestCase):
    def setUp(self):
        self.repo = RepositorioEmMemoriaParaTestes()
        app.dependency_overrides[obter_repositorio] = lambda: self.repo
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_saude_ok_e_erro_banco(self):
        resp_raiz = self.client.get("/")
        self.assertEqual(resp_raiz.status_code, 200)
        self.assertEqual(resp_raiz.json()["documentacao_interativa"], "/docs")

        resp = self.client.get("/api/saude")
        self.assertEqual(resp.status_code, 200)
        dados = resp.json()
        self.assertEqual(dados["status"], "ok")
        self.assertEqual(dados["api"], "online")
        self.assertTrue(dados["banco"]["conectado"])
        self.assertTrue(dados["banco"]["tabelas_ok"])

        self.repo.falhar_banco = True
        resp_erro = self.client.get("/api/saude")
        self.assertEqual(resp_erro.status_code, 503)
        self.assertEqual(resp_erro.json()["status"], "erro")
        self.assertFalse(resp_erro.json()["banco"]["conectado"])

    def test_cors_habilitado_para_frontend(self):
        resp = self.client.options(
            "/api/opcoes-pacote",
            headers={
                "Origin": "http://127.0.0.1:5500",
                "Access-Control-Request-Method": "GET",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.headers.get("access-control-allow-origin"), "*")

    def test_cardapio_categorias_produtos_opcoes(self):
        resp_cat = self.client.get("/api/categorias")
        self.assertEqual(resp_cat.status_code, 200)
        self.assertEqual(len(resp_cat.json()), 2)

        resp_cat_ativas = self.client.get("/api/categorias?somente_ativas=true")
        self.assertEqual(len(resp_cat_ativas.json()), 1)

        resp_prod = self.client.get("/api/produtos?categoria_id=1&somente_ativos=true")
        self.assertEqual(resp_prod.status_code, 200)
        self.assertEqual(len(resp_prod.json()), 2)

        resp_op = self.client.get("/api/opcoes-pacote?somente_disponiveis=true")
        self.assertEqual(resp_op.status_code, 200)
        opcoes = resp_op.json()
        self.assertEqual(len(opcoes), 1)
        self.assertEqual(opcoes[0]["preco"], 22.5)
        self.assertEqual(opcoes[0]["estoque_disponivel"], 5)
        self.assertTrue(opcoes[0]["disponivel"])

        resp_cardapio = self.client.get("/api/cardapio")
        self.assertEqual(resp_cardapio.status_code, 200)
        cardapio = resp_cardapio.json()
        self.assertIn("categorias", cardapio)
        self.assertIn("produtos", cardapio)
        self.assertIn("opcoes_pacote", cardapio)
        self.assertIn("combos", cardapio)

    def test_fluxo_completo_pedido_criar_listar_consultar_aceitar(self):
        # Criar pedido reserva 2 pacotes sem descontar estoque físico.
        resp_criar = self.client.post(
            "/api/pedidos",
            json={
                "observacao": "Entregar quente",
                "itens_pacote": [{"opcao_pacote_id": 1, "quantidade": 2}],
            },
        )
        self.assertEqual(resp_criar.status_code, 201)
        pedido = resp_criar.json()
        self.assertEqual(pedido["id"], 1)
        self.assertEqual(pedido["situacao"], "aguardando aceite")
        self.assertEqual(pedido["valor_total"], 45.0)
        self.assertEqual(pedido["itens_pacote"][0]["subtotal"], 45.0)

        # Estoque mostra 5 físicos, 2 reservados, 3 disponíveis.
        est = self.client.get("/api/estoque").json()["pacotes"][0]
        self.assertEqual(est["quantidade_total"], 5)
        self.assertEqual(est["quantidade_reservada"], 2)
        self.assertEqual(est["quantidade_disponivel"], 3)

        # Listar e consultar pedido.
        self.assertEqual(len(self.client.get("/api/pedidos").json()), 1)
        self.assertEqual(
            len(self.client.get("/api/pedidos?situacao=aguardando aceite").json()), 1
        )
        self.assertEqual(self.client.get("/api/pedidos/1").json()["id"], 1)
        self.assertEqual(self.client.get("/api/pedidos/999").status_code, 404)

        # Aceitar pedido desconta estoque físico e encerra reserva.
        resp_aceitar = self.client.patch("/api/pedidos/1/aceitar")
        self.assertEqual(resp_aceitar.status_code, 200)
        self.assertEqual(resp_aceitar.json()["situacao"], "aceito")
        self.assertEqual(
            resp_aceitar.json()["itens_pacote"][0]["reserva_situacao"], "confirmada"
        )

        est_pos = self.client.get("/api/estoque").json()["pacotes"][0]
        self.assertEqual(est_pos["quantidade_total"], 3)
        self.assertEqual(est_pos["quantidade_reservada"], 0)
        self.assertEqual(est_pos["quantidade_disponivel"], 3)

        # Não permite aceitar novamente.
        self.assertEqual(self.client.patch("/api/pedidos/1/aceitar").status_code, 409)

    def test_cancelar_pedido_aguardando_aceite_e_aceito(self):
        p1 = self.client.post(
            "/api/pedidos",
            json={"itens_pacote": [{"opcao_pacote_id": 1, "quantidade": 3}]},
        ).json()

        # Cancelar sem body libera reserva e preserva saldo físico.
        resp_cancel = self.client.patch(f"/api/pedidos/{p1['id']}/cancelar")
        self.assertEqual(resp_cancel.status_code, 200)
        self.assertEqual(resp_cancel.json()["situacao"], "cancelado")

        est = self.client.get("/api/estoque").json()["pacotes"][0]
        self.assertEqual(est["quantidade_total"], 5)
        self.assertEqual(est["quantidade_reservada"], 0)
        self.assertEqual(est["quantidade_disponivel"], 5)

        # Cancelar novamente gera 409.
        self.assertEqual(
            self.client.patch(f"/api/pedidos/{p1['id']}/cancelar").status_code, 409
        )

        # Pedido aceito exige informar devolução opcional explícita.
        p2 = self.client.post(
            "/api/pedidos",
            json={"itens_pacote": [{"opcao_pacote_id": 1, "quantidade": 2}]},
        ).json()
        self.client.patch(f"/api/pedidos/{p2['id']}/aceitar")
        self.assertEqual(
            self.client.patch(f"/api/pedidos/{p2['id']}/cancelar").status_code, 409
        )

        item_id = p2["itens_pacote"][0]["id"]
        resp_cancel_aceito = self.client.patch(
            f"/api/pedidos/{p2['id']}/cancelar",
            json={"retornar_itens_pacote_ids": [item_id]},
        )
        self.assertEqual(resp_cancel_aceito.status_code, 200)
        self.assertEqual(resp_cancel_aceito.json()["situacao"], "cancelado")
        self.assertEqual(
            self.client.get("/api/estoque").json()["pacotes"][0]["quantidade_total"], 5
        )

    def test_validacoes_pedido_vazio_estoque_insuficiente_e_item_inativo(self):
        # Pedido vazio -> 422
        resp_vazio = self.client.post("/api/pedidos", json={"itens_pacote": []})
        self.assertEqual(resp_vazio.status_code, 422)

        # Estoque insuficiente -> 409
        resp_insuf = self.client.post(
            "/api/pedidos",
            json={"itens_pacote": [{"opcao_pacote_id": 1, "quantidade": 99}]},
        )
        self.assertEqual(resp_insuf.status_code, 409)

        # Opção desativada -> 409
        resp_inativa = self.client.post(
            "/api/pedidos",
            json={"itens_pacote": [{"opcao_pacote_id": 2, "quantidade": 1}]},
        )
        self.assertEqual(resp_inativa.status_code, 409)

        # Opção inexistente -> 404
        resp_404 = self.client.post(
            "/api/pedidos",
            json={"itens_pacote": [{"opcao_pacote_id": 999, "quantidade": 1}]},
        )
        self.assertEqual(resp_404.status_code, 404)

    def test_estoque_entrada_ajuste_abertura_e_movimentacoes(self):
        resp_ent = self.client.post(
            "/api/estoque/entrada",
            json={"opcao_pacote_id": 1, "quantidade": 4, "motivo": "Lote da manhã"},
        )
        self.assertEqual(resp_ent.status_code, 201)
        self.assertEqual(resp_ent.json()["quantidade_total"], 9)
        self.assertEqual(resp_ent.json()["quantidade_disponivel"], 9)

        # Entrada inválida -> 422
        self.assertEqual(
            self.client.post(
                "/api/estoque/entrada", json={"opcao_pacote_id": 1, "quantidade": 0}
            ).status_code,
            422,
        )

        # Ajuste negativo válido
        resp_aj = self.client.post(
            "/api/estoque/ajuste",
            json={"opcao_pacote_id": 1, "quantidade": -2, "motivo": "Avaria"},
        )
        self.assertEqual(resp_aj.status_code, 200)
        self.assertEqual(resp_aj.json()["quantidade_total"], 7)

        # Abrir pacote transfere 1 pacote fechado para unidades de fritura
        resp_ab = self.client.post("/api/estoque/abrir-pacote", json={"opcao_pacote_id": 1})
        self.assertEqual(resp_ab.status_code, 200)
        self.assertEqual(resp_ab.json()["pacotes_restantes"], 6)
        self.assertEqual(resp_ab.json()["unidades_fritura_total"], 50)

        # Histórico de movimentações
        movs = self.client.get("/api/estoque/movimentacoes").json()
        self.assertEqual(len(movs), 1)
        self.assertEqual(movs[0]["tipo"], "entrada_pacotes")


class TesteRepositorioMySQLPersistencia(unittest.TestCase):
    """Garante que RepositorioMySQL usa transações, commit/rollback e regras do domínio."""

    @patch("repositorios.repositorio_mysql.conectar")
    def test_criar_pedido_usa_transacao_e_commit(self, conectar_mock):
        conexao = conectar_mock.return_value.__enter__.return_value
        cursor = conexao.cursor.return_value.__enter__.return_value
        cursor.lastrowid = 10

        # Ordem das consultas em criar_pedido:
        # 1) _carregar_opcao_com_bloqueio: opcao, estoque_pacotes, reservas_pacotes
        # 2) _buscar_pedido_por_cursor: pedidos, itens_pacote_pedido, itens_combo_pedido
        cursor.fetchone.side_effect = [
            {
                "id": 1,
                "produto_id": 1,
                "unidades_por_pacote": 25,
                "preco": Decimal("20.00"),
                "opcao_ativo": 1,
                "nome_produto": "Coxinha",
                "descricao_produto": "Tradicional",
                "produto_ativo": 1,
                "para_fritura": 1,
                "categoria_id": 1,
                "categoria_nome": "Salgados",
                "categoria_descricao": "",
                "categoria_ativo": 1,
            },
            {"quantidade": 5},
            {"reservado": 1},
            {
                "id": 10,
                "data_hora": datetime(2026, 12, 19, 23, 40, 0),
                "situacao": "aguardando aceite",
                "valor_total": Decimal("40.00"),
                "observacao": "Sem pimenta",
            },
        ]
        cursor.fetchall.side_effect = [
            [
                {
                    "id": 10,
                    "pedido_id": 10,
                    "opcao_pacote_id": 1,
                    "nome_produto": "Coxinha",
                    "unidades_por_pacote": 25,
                    "quantidade_pacotes": 2,
                    "preco_unitario": Decimal("20.00"),
                    "reserva_situacao": "ativa",
                }
            ],
            [],
        ]

        resultado = RepositorioMySQL().criar_pedido(
            itens_pacote=[{"opcao_pacote_id": 1, "quantidade": 2}],
            observacao="Sem pimenta",
        )

        conexao.start_transaction.assert_called_once_with()
        conexao.commit.assert_called_once()
        conexao.rollback.assert_not_called()
        self.assertEqual(resultado["id"], 10)
        self.assertEqual(resultado["valor_total"], Decimal("40.00"))
        self.assertEqual(resultado["situacao"], "aguardando aceite")

    @patch("repositorios.repositorio_mysql.conectar")
    def test_criar_pedido_sem_estoque_faz_rollback(self, conectar_mock):
        conexao = conectar_mock.return_value.__enter__.return_value
        cursor = conexao.cursor.return_value.__enter__.return_value
        cursor.fetchone.side_effect = [
            {
                "id": 1,
                "produto_id": 1,
                "unidades_por_pacote": 25,
                "preco": Decimal("20.00"),
                "opcao_ativo": 1,
                "nome_produto": "Coxinha",
                "descricao_produto": "",
                "produto_ativo": 1,
                "para_fritura": 1,
                "categoria_id": 1,
                "categoria_nome": "Salgados",
                "categoria_descricao": "",
                "categoria_ativo": 1,
            },
            {"quantidade": 2},
            {"reservado": 1},
        ]

        with self.assertRaisesRegex(ErroConflitoNegocio, "insuficientes"):
            RepositorioMySQL().criar_pedido(
                itens_pacote=[{"opcao_pacote_id": 1, "quantidade": 2}]
            )

        conexao.rollback.assert_called_once()
        conexao.commit.assert_not_called()

    @patch("repositorios.repositorio_mysql.conectar")
    def test_registrar_entrada_estoque_persiste_e_loga_movimentacao(self, conectar_mock):
        conexao = conectar_mock.return_value.__enter__.return_value
        cursor = conexao.cursor.return_value.__enter__.return_value
        cursor.fetchone.side_effect = [
            {
                "id": 1,
                "produto_id": 1,
                "unidades_por_pacote": 25,
                "preco": Decimal("20.00"),
                "opcao_ativo": 1,
                "nome_produto": "Coxinha",
                "descricao_produto": "",
                "produto_ativo": 1,
                "para_fritura": 1,
                "categoria_id": 1,
                "categoria_nome": "Salgados",
                "categoria_descricao": "",
                "categoria_ativo": 1,
            },
            {"quantidade": 3},
            {"reservado": 1},
        ]

        res = RepositorioMySQL().registrar_entrada_estoque(1, 5, "Reposição")

        conexao.commit.assert_called_once()
        self.assertEqual(res["quantidade_total"], 8)
        self.assertEqual(res["quantidade_reservada"], 1)
        self.assertEqual(res["quantidade_disponivel"], 7)

    @patch("repositorios.repositorio_mysql.conectar")
    def test_aceitar_pedido_desconta_estoque_e_confirma_reserva(self, conectar_mock):
        conexao = conectar_mock.return_value.__enter__.return_value
        cursor = conexao.cursor.return_value.__enter__.return_value
        cursor.fetchone.side_effect = [
            {
                "id": 7,
                "data_hora": datetime(2026, 12, 19, 23, 45, 0),
                "situacao": "aguardando aceite",
                "valor_total": Decimal("40.00"),
                "observacao": "",
            },
            {"quantidade": 5},
            {
                "id": 7,
                "data_hora": datetime(2026, 12, 19, 23, 45, 0),
                "situacao": "aceito",
                "valor_total": Decimal("40.00"),
                "observacao": "",
            },
        ]
        cursor.fetchall.side_effect = [
            [
                {
                    "item_pacote_id": 100,
                    "opcao_pacote_id": 1,
                    "produto_id": 1,
                    "quantidade_pacotes": 2,
                    "reserva_id": 50,
                    "quantidade_reservada": 2,
                    "reserva_situacao": "ativa",
                }
            ],
            [],  # escolhas de combo
            [
                {
                    "id": 100,
                    "pedido_id": 7,
                    "opcao_pacote_id": 1,
                    "nome_produto": "Coxinha",
                    "unidades_por_pacote": 25,
                    "quantidade_pacotes": 2,
                    "preco_unitario": Decimal("20.00"),
                    "reserva_situacao": "confirmada",
                }
            ],
            [],  # itens_combo_pedido
        ]

        res = RepositorioMySQL().aceitar_pedido(7)

        conexao.commit.assert_called_once()
        conexao.rollback.assert_not_called()
        self.assertEqual(res["situacao"], "aceito")
        # Confirma que descontou 5 - 2 = 3 no estoque_pacotes
        executados = [chamada.args for chamada in cursor.execute.call_args_list]
        self.assertTrue(
            any("UPDATE estoque_pacotes" in sql and params == (3, 1) for sql, params in executados if len(params) == 2)
        )

    @patch("repositorios.repositorio_mysql.conectar")
    def test_cancelar_pedido_aguardando_aceite_libera_reserva(self, conectar_mock):
        conexao = conectar_mock.return_value.__enter__.return_value
        cursor = conexao.cursor.return_value.__enter__.return_value
        cursor.fetchone.side_effect = [
            {
                "id": 8,
                "data_hora": datetime(2026, 12, 19, 23, 50, 0),
                "situacao": "aguardando aceite",
                "valor_total": Decimal("20.00"),
                "observacao": "",
            },
            {
                "id": 8,
                "data_hora": datetime(2026, 12, 19, 23, 50, 0),
                "situacao": "cancelado",
                "valor_total": Decimal("20.00"),
                "observacao": "",
            },
        ]
        cursor.fetchall.side_effect = [
            [
                {
                    "id": 101,
                    "pedido_id": 8,
                    "opcao_pacote_id": 1,
                    "nome_produto": "Coxinha",
                    "unidades_por_pacote": 25,
                    "quantidade_pacotes": 1,
                    "preco_unitario": Decimal("20.00"),
                    "reserva_situacao": "liberada",
                }
            ],
            [],
        ]

        res = RepositorioMySQL().cancelar_pedido(8)

        conexao.commit.assert_called_once()
        self.assertEqual(res["situacao"], "cancelado")
        self.assertEqual(res["itens_pacote"][0]["reserva_situacao"], "liberada")


class TesteSetupInicializacao(unittest.TestCase):
    def test_extrai_todas_as_13_tabelas_do_sql(self):
        comandos = extrair_comandos_tabelas(ARQUIVO_SQL.read_text(encoding="utf-8"))
        self.assertEqual(len(comandos), 13)
        self.assertTrue(all(cmd.upper().startswith("CREATE TABLE IF NOT EXISTS") for cmd in comandos))

    @patch("api.setup_banco.RepositorioMySQL.verificar_estrutura")
    @patch("api.setup_banco.mysql.connector.connect")
    @patch("api.setup_banco.ler_configuracao_banco")
    def test_preparar_estrutura_banco_executa_create_database_e_tabelas(
        self, ler_config_mock, connect_mock, verificar_mock
    ):
        ler_config_mock.return_value = {
            "host": "127.0.0.1",
            "port": 3306,
            "user": "root",
            "password": "secret",
            "database": "faz_pedido",
        }
        verificar_mock.return_value = {
            "banco": "faz_pedido",
            "tabelas": ["categorias"],
            "pendencias": [],
        }
        conexao = connect_mock.return_value.__enter__.return_value
        cursor = conexao.cursor.return_value.__enter__.return_value

        resultado = preparar_estrutura_banco()

        self.assertEqual(resultado["banco"], "faz_pedido")
        # 1 CREATE DATABASE + 1 USE + 13 CREATE TABLE = 15 execuções
        self.assertEqual(cursor.execute.call_count, 15)
        conexao.commit.assert_called_once()

    def test_ler_e_salvar_env(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / ".env"
            dados = {
                "DB_HOST": "127.0.0.1",
                "DB_PORT": "3306",
                "DB_USER": "root",
                "DB_PASSWORD": "minha_senha",
                "DB_NAME": "faz_pedido",
            }
            salvar_arquivo_env(caminho, dados)
            lido = ler_arquivo_env(caminho)
            self.assertEqual(lido, dados)


if __name__ == "__main__":
    unittest.main()
