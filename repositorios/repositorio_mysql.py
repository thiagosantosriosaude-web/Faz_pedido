"""Acesso e persistência no MySQL do Faz Pedido.

Conferência da estrutura: execute com `python -m repositorios.repositorio_mysql`.
"""

from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from typing import Any, TypedDict, TypeGuard

import mysql.connector

from models.categoria import Categoria
from models.combo import Combo
from models.item_combo import ItemCombo
from models.item_pacote import ItemPacote
from models.opcao_pacote import OpcaoPacote
from models.pedido import Pedido
from models.produto import Produto
from services.categoria_service import CategoriaService
from services.combo_service import ComboService
from services.estoque_service import EstoqueService
from services.opcao_pacote_service import OpcaoPacoteService
from services.pedido_service import PedidoService
from services.produto_service import ProdutoService

if __package__:
    from .banco import ErroBanco, conectar
else:  # Execução direta do arquivo pelo VS Code.
    from banco import ErroBanco, conectar


class ErroRecursoNaoEncontrado(LookupError):
    """Recurso solicitado não foi encontrado no banco de dados."""


class ErroConflitoNegocio(ValueError):
    """Conflito de regra de negócio (estoque insuficiente, situação inválida, etc.)."""


# Estrutura mínima do pedido de pacotes, conforme as páginas 16 a 18 do guia.
COLUNAS_ESPERADAS = {
    "categorias": {"id", "nome", "descricao", "ativo"},
    "produtos": {"id", "categoria_id", "nome", "descricao", "para_fritura", "ativo"},
    "opcoes_pacote": {"id", "produto_id", "unidades_por_pacote", "preco", "ativo"},
    "estoque_pacotes": {"opcao_pacote_id", "quantidade"},
    "pedidos": {"id", "data_hora", "situacao", "valor_total", "observacao"},
    "itens_pacote_pedido": {
        "id", "pedido_id", "opcao_pacote_id", "nome_produto", "unidades_por_pacote",
        "quantidade_pacotes", "preco_unitario",
    },
    "reservas_pacotes": {"id", "item_pacote_id", "quantidade", "situacao"},
}

Vinculo = tuple[str, str, str, str]

VINCULOS_ESPERADOS: set[Vinculo] = {
    ("produtos", "categoria_id", "categorias", "id"),
    ("opcoes_pacote", "produto_id", "produtos", "id"),
    ("estoque_pacotes", "opcao_pacote_id", "opcoes_pacote", "id"),
    ("itens_pacote_pedido", "pedido_id", "pedidos", "id"),
    ("itens_pacote_pedido", "opcao_pacote_id", "opcoes_pacote", "id"),
    ("reservas_pacotes", "item_pacote_id", "itens_pacote_pedido", "id"),
}

_ERNO_TABELA_INEXISTENTE = 1146


def _vinculo_valido(linha: object) -> TypeGuard[Vinculo]:
    """Cada chave estrangeira identifica tabela e coluna de origem e destino."""
    return (
        isinstance(linha, tuple)
        and len(linha) == 4
        and all(isinstance(campo, str) for campo in linha)
    )


def _para_decimal(valor: Any) -> Decimal:
    if isinstance(valor, Decimal):
        return valor
    return Decimal(str(valor))


def _tabela_inexistente(erro: mysql.connector.Error) -> bool:
    return getattr(erro, "errno", None) == _ERNO_TABELA_INEXISTENTE


class ResultadoEstrutura(TypedDict):
    banco: str
    tabelas: list[str]
    pendencias: list[str]


class RepositorioMySQL:
    def verificar_estrutura(self) -> ResultadoEstrutura:
        """Consulta apenas os metadados do banco selecionado no .env."""
        with conectar() as conexao:
            banco = conexao.database
            if not banco:
                raise ErroBanco("Nenhum banco selecionado. Confira DB_NAME no .env.")

            conexao.start_transaction(readonly=True)
            with conexao.cursor() as cursor:
                cursor.execute("""
                    SELECT c.table_name, c.column_name
                    FROM information_schema.columns c
                    JOIN information_schema.tables t
                      ON t.table_schema = c.table_schema AND t.table_name = c.table_name
                    WHERE c.table_schema = DATABASE() AND t.table_type = 'BASE TABLE'
                """)
                tabelas: dict[str, set[str]] = {}
                for tabela, coluna in cursor.fetchall():
                    if not isinstance(tabela, str) or not isinstance(coluna, str):
                        raise ErroBanco("O MySQL retornou um nome de tabela ou coluna inválido.")
                    tabelas.setdefault(tabela, set()).add(coluna)

                cursor.execute("""
                    SELECT table_name, column_name, referenced_table_name, referenced_column_name
                    FROM information_schema.key_column_usage
                    WHERE table_schema = DATABASE() AND referenced_table_schema = DATABASE()
                """)
                vinculos: set[Vinculo] = set()
                for linha in cursor.fetchall():
                    if not _vinculo_valido(linha):
                        raise ErroBanco("O MySQL retornou um vínculo inválido entre tabelas.")
                    vinculos.add(linha)

        pendencias = []
        for tabela, esperadas in COLUNAS_ESPERADAS.items():
            if tabela not in tabelas:
                pendencias.append(f"Falta a tabela {tabela}.")
                continue
            for coluna in sorted(esperadas - tabelas[tabela]):
                pendencias.append(f"Falta a coluna {tabela}.{coluna}.")

        for tabela, coluna, destino, chave in sorted(VINCULOS_ESPERADOS - vinculos):
            if coluna in tabelas.get(tabela, set()) and chave in tabelas.get(destino, set()):
                pendencias.append(f"Falta o vínculo de {tabela}.{coluna} para {destino}.{chave}.")

        return {"banco": banco, "tabelas": sorted(tabelas), "pendencias": pendencias}

    def verificar_saude(self) -> dict[str, Any]:
        """Verifica conectividade e integridade básica da estrutura do banco."""
        estrutura = self.verificar_estrutura()
        return {
            "conectado": True,
            "nome": estrutura["banco"],
            "tabelas_ok": len(estrutura["pendencias"]) == 0,
            "total_tabelas": len(estrutura["tabelas"]),
            "pendencias": estrutura["pendencias"],
        }

    # ============================ CARDÁPIO ============================

    def listar_categorias(self, somente_ativas: bool = False) -> list[dict[str, Any]]:
        query = "SELECT id, nome, descricao, ativo FROM categorias"
        if somente_ativas:
            query += " WHERE ativo = 1"
        query += " ORDER BY nome, id"

        with conectar() as conexao:
            conexao.start_transaction(readonly=True)
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(query)
                linhas = cursor.fetchall()

        return [
            {
                "id": int(linha["id"]),
                "nome": linha["nome"],
                "descricao": linha["descricao"] or "",
                "ativo": bool(linha["ativo"]),
            }
            for linha in linhas
        ]

    def listar_produtos(
        self,
        categoria_id: int | None = None,
        somente_ativos: bool = False,
        para_fritura: bool | None = None,
    ) -> list[dict[str, Any]]:
        condicoes = []
        parametros: list[Any] = []
        if categoria_id is not None:
            condicoes.append("p.categoria_id = %s")
            parametros.append(categoria_id)
        if somente_ativos:
            condicoes.append("p.ativo = 1 AND c.ativo = 1")
        if para_fritura is not None:
            condicoes.append("p.para_fritura = %s")
            parametros.append(1 if para_fritura else 0)

        where = f" WHERE {' AND '.join(condicoes)}" if condicoes else ""
        query = f"""
            SELECT
                p.id,
                p.nome,
                p.descricao,
                p.ativo,
                p.categoria_id,
                c.nome AS categoria_nome,
                c.ativo AS categoria_ativo,
                p.para_fritura
            FROM produtos p
            JOIN categorias c ON c.id = p.categoria_id
            {where}
            ORDER BY c.nome, p.nome, p.id
        """

        with conectar() as conexao:
            conexao.start_transaction(readonly=True)
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(query, tuple(parametros))
                linhas = cursor.fetchall()

        resultado = []
        for linha in linhas:
            ativo = bool(linha["ativo"])
            categoria_ativo = bool(linha["categoria_ativo"])
            resultado.append({
                "id": int(linha["id"]),
                "nome": linha["nome"],
                "descricao": linha["descricao"] or "",
                "ativo": ativo,
                "categoria_id": int(linha["categoria_id"]),
                "categoria_nome": linha["categoria_nome"],
                "categoria_ativo": categoria_ativo,
                "para_fritura": bool(linha["para_fritura"]),
                "disponivel_para_venda": ativo and categoria_ativo,
            })
        return resultado

    def listar_opcoes_pacote(
        self,
        produto_id: int | None = None,
        categoria_id: int | None = None,
        somente_ativos: bool = False,
        somente_disponiveis: bool = False,
    ) -> list[dict[str, Any]]:
        condicoes = []
        parametros: list[Any] = []
        if produto_id is not None:
            condicoes.append("op.produto_id = %s")
            parametros.append(produto_id)
        if categoria_id is not None:
            condicoes.append("p.categoria_id = %s")
            parametros.append(categoria_id)
        if somente_ativos or somente_disponiveis:
            condicoes.append("op.ativo = 1 AND p.ativo = 1 AND c.ativo = 1")

        where = f" WHERE {' AND '.join(condicoes)}" if condicoes else ""
        query = f"""
            SELECT
                op.id,
                op.produto_id,
                p.nome AS nome_produto,
                p.descricao AS descricao_produto,
                p.ativo AS produto_ativo,
                p.categoria_id,
                c.nome AS categoria_nome,
                c.ativo AS categoria_ativo,
                op.unidades_por_pacote,
                op.preco,
                op.ativo,
                COALESCE(ep.quantidade, 0) AS estoque_total,
                COALESCE(res.reservado, 0) AS estoque_reservado
            FROM opcoes_pacote op
            JOIN produtos p ON p.id = op.produto_id
            JOIN categorias c ON c.id = p.categoria_id
            LEFT JOIN estoque_pacotes ep ON ep.opcao_pacote_id = op.id
            LEFT JOIN (
                SELECT
                    ip.opcao_pacote_id,
                    COALESCE(SUM(rp.quantidade), 0) AS reservado
                FROM reservas_pacotes rp
                JOIN itens_pacote_pedido ip ON ip.id = rp.item_pacote_id
                WHERE rp.situacao = 'ativa'
                GROUP BY ip.opcao_pacote_id
            ) res ON res.opcao_pacote_id = op.id
            {where}
            ORDER BY c.nome, p.nome, op.unidades_por_pacote, op.id
        """

        with conectar() as conexao:
            conexao.start_transaction(readonly=True)
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(query, tuple(parametros))
                linhas = cursor.fetchall()

        opcoes = []
        for linha in linhas:
            ativo = bool(linha["ativo"])
            disponivel_para_venda = (
                ativo and bool(linha["produto_ativo"]) and bool(linha["categoria_ativo"])
            )
            estoque_total = int(linha["estoque_total"] or 0)
            estoque_reservado = int(linha["estoque_reservado"] or 0)
            estoque_disponivel = max(0, estoque_total - estoque_reservado)
            disponivel = disponivel_para_venda and estoque_disponivel > 0

            if somente_disponiveis and not disponivel:
                continue

            opcoes.append({
                "id": int(linha["id"]),
                "produto_id": int(linha["produto_id"]),
                "nome_produto": linha["nome_produto"],
                "descricao_produto": linha["descricao_produto"] or "",
                "categoria_id": int(linha["categoria_id"]),
                "categoria_nome": linha["categoria_nome"],
                "unidades_por_pacote": int(linha["unidades_por_pacote"]),
                "preco": _para_decimal(linha["preco"]),
                "ativo": ativo,
                "disponivel_para_venda": disponivel_para_venda,
                "estoque_total": estoque_total,
                "estoque_reservado": estoque_reservado,
                "estoque_disponivel": estoque_disponivel,
                "disponivel": disponivel,
            })
        return opcoes

    def listar_combos(self, somente_ativos: bool = False) -> list[dict[str, Any]]:
        query = "SELECT id, nome, quantidade, preco, descricao, ativo FROM combos"
        if somente_ativos:
            query += " WHERE ativo = 1"
        query += " ORDER BY quantidade, nome, id"

        try:
            with conectar() as conexao:
                conexao.start_transaction(readonly=True)
                with conexao.cursor(dictionary=True) as cursor:
                    cursor.execute(query)
                    linhas = cursor.fetchall()
        except mysql.connector.Error as erro:
            if _tabela_inexistente(erro):
                return []
            raise

        return [
            {
                "id": int(linha["id"]),
                "nome": linha["nome"],
                "quantidade": int(linha["quantidade"]),
                "preco": _para_decimal(linha["preco"]),
                "descricao": linha["descricao"] or "",
                "ativo": bool(linha["ativo"]),
            }
            for linha in linhas
        ]

    # ============================ ESTOQUE =============================

    def consultar_estoque(
        self,
        produto_id: int | None = None,
        somente_ativos: bool = False,
    ) -> dict[str, list[dict[str, Any]]]:
        opcoes = self.listar_opcoes_pacote(
            produto_id=produto_id,
            somente_ativos=somente_ativos,
        )
        pacotes = [
            {
                "opcao_pacote_id": item["id"],
                "produto_id": item["produto_id"],
                "nome_produto": item["nome_produto"],
                "categoria_id": item["categoria_id"],
                "categoria_nome": item["categoria_nome"],
                "unidades_por_pacote": item["unidades_por_pacote"],
                "preco": item["preco"],
                "ativo": item["ativo"],
                "disponivel_para_venda": item["disponivel_para_venda"],
                "quantidade_total": item["estoque_total"],
                "quantidade_reservada": item["estoque_reservado"],
                "quantidade_disponivel": item["estoque_disponivel"],
            }
            for item in opcoes
        ]

        unidades_fritura = self._listar_estoque_unidades(
            produto_id=produto_id,
            somente_ativos=somente_ativos,
        )
        return {"pacotes": pacotes, "unidades_fritura": unidades_fritura}

    def _listar_estoque_unidades(
        self,
        produto_id: int | None = None,
        somente_ativos: bool = False,
    ) -> list[dict[str, Any]]:
        condicoes = ["p.para_fritura = 1"]
        parametros: list[Any] = []
        if produto_id is not None:
            condicoes.append("p.id = %s")
            parametros.append(produto_id)
        if somente_ativos:
            condicoes.append("p.ativo = 1 AND c.ativo = 1")

        query = f"""
            SELECT
                p.id AS produto_id,
                p.nome AS nome_produto,
                p.categoria_id,
                c.nome AS categoria_nome,
                p.ativo,
                c.ativo AS categoria_ativo,
                COALESCE(eu.quantidade, 0) AS quantidade_total,
                COALESCE(res.reservado, 0) AS quantidade_reservada
            FROM produtos p
            JOIN categorias c ON c.id = p.categoria_id
            LEFT JOIN estoque_unidades eu ON eu.produto_id = p.id
            LEFT JOIN (
                SELECT
                    ec.produto_id,
                    COALESCE(SUM(ru.quantidade), 0) AS reservado
                FROM reservas_unidades ru
                JOIN escolhas_combo ec ON ec.id = ru.escolha_combo_id
                WHERE ru.situacao = 'ativa'
                GROUP BY ec.produto_id
            ) res ON res.produto_id = p.id
            WHERE {' AND '.join(condicoes)}
            ORDER BY c.nome, p.nome, p.id
        """

        try:
            with conectar() as conexao:
                conexao.start_transaction(readonly=True)
                with conexao.cursor(dictionary=True) as cursor:
                    cursor.execute(query, tuple(parametros))
                    linhas = cursor.fetchall()
        except mysql.connector.Error as erro:
            if _tabela_inexistente(erro):
                return []
            raise

        resultado = []
        for linha in linhas:
            total = int(linha["quantidade_total"] or 0)
            reservada = int(linha["quantidade_reservada"] or 0)
            resultado.append({
                "produto_id": int(linha["produto_id"]),
                "nome_produto": linha["nome_produto"],
                "categoria_id": int(linha["categoria_id"]),
                "categoria_nome": linha["categoria_nome"],
                "ativo": bool(linha["ativo"]),
                "disponivel_para_venda": bool(linha["ativo"]) and bool(linha["categoria_ativo"]),
                "quantidade_total": total,
                "quantidade_reservada": reservada,
                "quantidade_disponivel": max(0, total - reservada),
            })
        return resultado

    def registrar_entrada_estoque(
        self,
        opcao_pacote_id: int,
        quantidade: int,
        motivo: str = "",
    ) -> dict[str, Any]:
        motivo_limpo = motivo.strip() if isinstance(motivo, str) else ""

        with conectar() as conexao:
            conexao.start_transaction()
            try:
                with conexao.cursor(dictionary=True) as cursor:
                    info = self._carregar_opcao_com_bloqueio(cursor, opcao_pacote_id)
                    estoque_srv = self._hidratar_estoque_opcao(info)
                    novo_saldo = estoque_srv.entrada_pacotes(opcao_pacote_id, quantidade)

                    cursor.execute(
                        """
                        INSERT INTO estoque_pacotes (opcao_pacote_id, quantidade)
                        VALUES (%s, %s)
                        ON DUPLICATE KEY UPDATE quantidade = %s
                        """,
                        (opcao_pacote_id, novo_saldo, novo_saldo),
                    )
                    self._registrar_movimentacao(
                        cursor,
                        tipo="entrada_pacotes",
                        produto_id=info["produto_id"],
                        opcao_pacote_id=opcao_pacote_id,
                        variacao_pacotes=quantidade,
                        variacao_unidades=0,
                        motivo=motivo_limpo or "Entrada de pacotes",
                    )
                conexao.commit()
            except Exception:
                conexao.rollback()
                raise

        reservada = info["estoque_reservado"]
        return {
            "opcao_pacote_id": opcao_pacote_id,
            "produto_id": info["produto_id"],
            "nome_produto": info["nome_produto"],
            "unidades_por_pacote": info["unidades_por_pacote"],
            "quantidade_adicionada": quantidade,
            "quantidade_total": novo_saldo,
            "quantidade_reservada": reservada,
            "quantidade_disponivel": max(0, novo_saldo - reservada),
            "motivo": motivo_limpo or "Entrada de pacotes",
        }

    def ajustar_estoque_pacotes(
        self,
        opcao_pacote_id: int,
        quantidade: int,
        motivo: str,
    ) -> dict[str, Any]:
        with conectar() as conexao:
            conexao.start_transaction()
            try:
                with conexao.cursor(dictionary=True) as cursor:
                    info = self._carregar_opcao_com_bloqueio(cursor, opcao_pacote_id)
                    estoque_srv = self._hidratar_estoque_opcao(info)
                    try:
                        novo_saldo = estoque_srv.ajustar_pacotes(
                            opcao_pacote_id, quantidade, motivo
                        )
                    except ValueError as erro:
                        mensagem = str(erro)
                        if "negativo" in mensagem or "reservados" in mensagem:
                            raise ErroConflitoNegocio(mensagem) from None
                        raise

                    cursor.execute(
                        """
                        INSERT INTO estoque_pacotes (opcao_pacote_id, quantidade)
                        VALUES (%s, %s)
                        ON DUPLICATE KEY UPDATE quantidade = %s
                        """,
                        (opcao_pacote_id, novo_saldo, novo_saldo),
                    )
                    self._registrar_movimentacao(
                        cursor,
                        tipo="ajuste_pacotes",
                        produto_id=info["produto_id"],
                        opcao_pacote_id=opcao_pacote_id,
                        variacao_pacotes=quantidade,
                        variacao_unidades=0,
                        motivo=motivo.strip(),
                    )
                conexao.commit()
            except Exception:
                conexao.rollback()
                raise

        reservada = info["estoque_reservado"]
        return {
            "opcao_pacote_id": opcao_pacote_id,
            "produto_id": info["produto_id"],
            "nome_produto": info["nome_produto"],
            "unidades_por_pacote": info["unidades_por_pacote"],
            "variacao_pacotes": quantidade,
            "quantidade_total": novo_saldo,
            "quantidade_reservada": reservada,
            "quantidade_disponivel": max(0, novo_saldo - reservada),
            "motivo": motivo.strip(),
        }

    def abrir_pacote_estoque(self, opcao_pacote_id: int) -> dict[str, Any]:
        with conectar() as conexao:
            conexao.start_transaction()
            try:
                with conexao.cursor(dictionary=True) as cursor:
                    info = self._carregar_opcao_com_bloqueio(cursor, opcao_pacote_id)
                    cursor.execute(
                        """
                        SELECT quantidade
                        FROM estoque_unidades
                        WHERE produto_id = %s
                        FOR UPDATE
                        """,
                        (info["produto_id"],),
                    )
                    linha_unidades = cursor.fetchone()
                    unidades_atuais = int(linha_unidades["quantidade"]) if linha_unidades else 0

                    estoque_srv = self._hidratar_estoque_opcao(info, unidades_atuais=unidades_atuais)
                    try:
                        estoque_srv.abrir_pacote(opcao_pacote_id)
                    except ValueError as erro:
                        raise ErroConflitoNegocio(str(erro)) from None

                    novo_pacotes = estoque_srv.consultar_pacotes(opcao_pacote_id)
                    novas_unidades = estoque_srv.consultar_unidades_fritura(info["produto_id"])

                    cursor.execute(
                        """
                        INSERT INTO estoque_pacotes (opcao_pacote_id, quantidade)
                        VALUES (%s, %s)
                        ON DUPLICATE KEY UPDATE quantidade = %s
                        """,
                        (opcao_pacote_id, novo_pacotes, novo_pacotes),
                    )
                    cursor.execute(
                        """
                        INSERT INTO estoque_unidades (produto_id, quantidade)
                        VALUES (%s, %s)
                        ON DUPLICATE KEY UPDATE quantidade = %s
                        """,
                        (info["produto_id"], novas_unidades, novas_unidades),
                    )
                    self._registrar_movimentacao(
                        cursor,
                        tipo="abertura_pacote",
                        produto_id=info["produto_id"],
                        opcao_pacote_id=opcao_pacote_id,
                        variacao_pacotes=-1,
                        variacao_unidades=info["unidades_por_pacote"],
                        motivo="Abertura de pacote para fritura",
                    )
                conexao.commit()
            except Exception:
                conexao.rollback()
                raise

        return {
            "opcao_pacote_id": opcao_pacote_id,
            "produto_id": info["produto_id"],
            "nome_produto": info["nome_produto"],
            "unidades_adicionadas": info["unidades_por_pacote"],
            "pacotes_restantes": novo_pacotes,
            "unidades_fritura_total": novas_unidades,
        }

    def listar_movimentacoes_estoque(
        self,
        limite: int = 50,
        opcao_pacote_id: int | None = None,
        produto_id: int | None = None,
    ) -> list[dict[str, Any]]:
        condicoes = []
        parametros: list[Any] = []
        if opcao_pacote_id is not None:
            condicoes.append("m.opcao_pacote_id = %s")
            parametros.append(opcao_pacote_id)
        if produto_id is not None:
            condicoes.append("m.produto_id = %s")
            parametros.append(produto_id)

        where = f" WHERE {' AND '.join(condicoes)}" if condicoes else ""
        parametros.append(limite)
        query = f"""
            SELECT
                m.id,
                m.data_hora,
                m.tipo,
                m.produto_id,
                p.nome AS nome_produto,
                m.opcao_pacote_id,
                m.variacao_pacotes,
                m.variacao_unidades,
                m.motivo,
                m.pedido_id
            FROM movimentacoes_estoque m
            LEFT JOIN produtos p ON p.id = m.produto_id
            {where}
            ORDER BY m.data_hora DESC, m.id DESC
            LIMIT %s
        """

        try:
            with conectar() as conexao:
                conexao.start_transaction(readonly=True)
                with conexao.cursor(dictionary=True) as cursor:
                    cursor.execute(query, tuple(parametros))
                    linhas = cursor.fetchall()
        except mysql.connector.Error as erro:
            if _tabela_inexistente(erro):
                return []
            raise

        return [
            {
                "id": int(linha["id"]),
                "data_hora": linha["data_hora"],
                "tipo": linha["tipo"],
                "produto_id": int(linha["produto_id"]) if linha["produto_id"] is not None else None,
                "nome_produto": linha["nome_produto"],
                "opcao_pacote_id": (
                    int(linha["opcao_pacote_id"])
                    if linha["opcao_pacote_id"] is not None
                    else None
                ),
                "variacao_pacotes": int(linha["variacao_pacotes"] or 0),
                "variacao_unidades": int(linha["variacao_unidades"] or 0),
                "motivo": linha["motivo"] or "",
                "pedido_id": int(linha["pedido_id"]) if linha["pedido_id"] is not None else None,
            }
            for linha in linhas
        ]

    # ============================ PEDIDOS =============================

    def criar_pedido(
        self,
        itens_pacote: list[dict[str, Any]],
        observacao: str = "",
        itens_combo: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        itens_combo = itens_combo or []
        pedido = Pedido(observacao=observacao)
        if not itens_pacote and not itens_combo:
            raise ValueError("O pedido precisa ter pelo menos um item")

        opcoes_ids = sorted({int(item["opcao_pacote_id"]) for item in itens_pacote})
        combos_ids = sorted({int(item["combo_id"]) for item in itens_combo})
        produtos_combo_ids = sorted({
            int(escolha["produto_id"])
            for item in itens_combo
            for escolha in item.get("escolhas", [])
        })

        with conectar() as conexao:
            conexao.start_transaction()
            try:
                with conexao.cursor(dictionary=True) as cursor:
                    categorias_srv = CategoriaService()
                    produtos_srv = ProdutoService(categorias_srv)
                    opcoes_srv = OpcaoPacoteService(produtos_srv)
                    combos_srv = ComboService()
                    estoque_srv = EstoqueService(opcoes_srv)

                    categorias_para_desativar: set[int] = set()
                    produtos_para_desativar: set[int] = set()
                    opcoes_para_desativar: set[int] = set()

                    # 1. Carregar e bloquear pacotes solicitados.
                    for op_id in opcoes_ids:
                        info = self._carregar_opcao_com_bloqueio(cursor, op_id)
                        self._registrar_entidades_opcao(
                            info,
                            categorias_srv,
                            produtos_srv,
                            opcoes_srv,
                            estoque_srv,
                            categorias_para_desativar,
                            produtos_para_desativar,
                            opcoes_para_desativar,
                        )

                    # 2. Carregar combos e bloquear unidades de fritura (se houver).
                    if combos_ids:
                        for combo_id in combos_ids:
                            cursor.execute(
                                """
                                SELECT id, nome, quantidade, preco, descricao, ativo
                                FROM combos
                                WHERE id = %s
                                """,
                                (combo_id,),
                            )
                            linha_combo = cursor.fetchone()
                            if not linha_combo:
                                raise ErroRecursoNaoEncontrado(
                                    f"Combo {combo_id} não encontrado"
                                )
                            combo_obj = Combo(
                                linha_combo["nome"],
                                int(linha_combo["quantidade"]),
                                _para_decimal(linha_combo["preco"]),
                                linha_combo["descricao"] or "",
                            )
                            if not bool(linha_combo["ativo"]):
                                combo_obj.desativar()
                            combos_srv.combos[combo_id] = combo_obj

                        for prod_id in produtos_combo_ids:
                            info_prod = self._carregar_produto_unidades_com_bloqueio(
                                cursor, prod_id
                            )
                            self._registrar_entidade_produto_unidades(
                                info_prod,
                                categorias_srv,
                                produtos_srv,
                                estoque_srv,
                                categorias_para_desativar,
                                produtos_para_desativar,
                            )

                    # Aplicar status de inativação após construir as referências.
                    for op_id in opcoes_para_desativar:
                        opcoes_srv.opcoes[op_id].desativar()
                    for prod_id in produtos_para_desativar:
                        produtos_srv.produtos[prod_id].desativar()
                    for cat_id in categorias_para_desativar:
                        categorias_srv.categorias[cat_id].desativar()

                    # 3. Montar e validar o pedido pelas classes e PedidoService existentes.
                    itens_pacote_ids_ordenados: list[int] = []
                    itens_combo_meta: list[tuple[int, list[int]]] = []
                    try:
                        for item_req in itens_pacote:
                            op_id = int(item_req["opcao_pacote_id"])
                            qtd = int(item_req["quantidade"])
                            opcao = opcoes_srv.buscar(op_id)
                            pedido.adicionar_pacote(ItemPacote(opcao, qtd))
                            itens_pacote_ids_ordenados.append(op_id)

                        for combo_req in itens_combo:
                            combo_id = int(combo_req["combo_id"])
                            item_combo = ItemCombo(combos_srv.buscar(combo_id))
                            produtos_escolhas_ids: list[int] = []
                            for escolha in combo_req.get("escolhas", []):
                                prod_id = int(escolha["produto_id"])
                                qtd = int(escolha["quantidade"])
                                item_combo.adicionar_produto(
                                    produtos_srv.buscar(prod_id), qtd
                                )
                                produtos_escolhas_ids.append(prod_id)
                            pedido.adicionar_combo(item_combo)
                            itens_combo_meta.append((combo_id, produtos_escolhas_ids))

                        servico_pedido = PedidoService(estoque_srv)
                        servico_pedido.enviar(pedido)
                    except ValueError as erro:
                        mensagem = str(erro)
                        if "insuficientes" in mensagem or "desativado" in mensagem:
                            raise ErroConflitoNegocio(mensagem) from None
                        raise

                    # 4. Persistir pedido, itens e reservas no MySQL.
                    valor_total = pedido.calcular_total()
                    cursor.execute(
                        """
                        INSERT INTO pedidos (situacao, valor_total, observacao)
                        VALUES (%s, %s, %s)
                        """,
                        (pedido.situacao, valor_total, pedido.observacao),
                    )
                    pedido_id = int(cursor.lastrowid)

                    for op_id, item_pacote in zip(
                        itens_pacote_ids_ordenados, pedido.listar_pacotes()
                    ):
                        cursor.execute(
                            """
                            INSERT INTO itens_pacote_pedido (
                                pedido_id,
                                opcao_pacote_id,
                                nome_produto,
                                unidades_por_pacote,
                                quantidade_pacotes,
                                preco_unitario
                            ) VALUES (%s, %s, %s, %s, %s, %s)
                            """,
                            (
                                pedido_id,
                                op_id,
                                item_pacote.nome_produto,
                                item_pacote.unidades_por_pacote,
                                item_pacote.quantidade,
                                item_pacote.preco_unitario,
                            ),
                        )
                        item_pacote_id = int(cursor.lastrowid)
                        cursor.execute(
                            """
                            INSERT INTO reservas_pacotes (item_pacote_id, quantidade, situacao)
                            VALUES (%s, %s, 'ativa')
                            """,
                            (item_pacote_id, item_pacote.quantidade),
                        )

                    for (combo_id, prod_ids), item_combo in zip(
                        itens_combo_meta, pedido.listar_combos()
                    ):
                        cursor.execute(
                            """
                            INSERT INTO itens_combo_pedido (
                                pedido_id,
                                combo_id,
                                nome_combo,
                                quantidade_total,
                                preco
                            ) VALUES (%s, %s, %s, %s, %s)
                            """,
                            (
                                pedido_id,
                                combo_id,
                                item_combo.nome_combo,
                                item_combo.quantidade_combo,
                                item_combo.preco_combo,
                            ),
                        )
                        item_combo_id = int(cursor.lastrowid)
                        for prod_id, escolha in zip(prod_ids, item_combo.listar_escolhas()):
                            cursor.execute(
                                """
                                INSERT INTO escolhas_combo (
                                    item_combo_id,
                                    produto_id,
                                    nome_produto,
                                    quantidade
                                ) VALUES (%s, %s, %s, %s)
                                """,
                                (
                                    item_combo_id,
                                    prod_id,
                                    escolha["nome"],
                                    escolha["quantidade"],
                                ),
                            )
                            escolha_id = int(cursor.lastrowid)
                            cursor.execute(
                                """
                                INSERT INTO reservas_unidades (
                                    escolha_combo_id, quantidade, situacao
                                ) VALUES (%s, %s, 'ativa')
                                """,
                                (escolha_id, escolha["quantidade"]),
                            )

                    pedido_criado = self._buscar_pedido_por_cursor(cursor, pedido_id)
                conexao.commit()
            except Exception:
                conexao.rollback()
                raise

        return pedido_criado

    def listar_pedidos(self, situacao: str | None = None) -> list[dict[str, Any]]:
        parametros: list[Any] = []
        where = ""
        if situacao is not None and situacao.strip():
            where = " WHERE situacao = %s"
            parametros.append(situacao.strip())

        with conectar() as conexao:
            conexao.start_transaction(readonly=True)
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(
                    f"""
                    SELECT id, data_hora, situacao, valor_total, observacao
                    FROM pedidos
                    {where}
                    ORDER BY data_hora DESC, id DESC
                    """,
                    tuple(parametros),
                )
                linhas_pedidos = cursor.fetchall()
                return self._montar_pedidos_com_itens(cursor, linhas_pedidos)

    def consultar_pedido(self, pedido_id: int) -> dict[str, Any]:
        with conectar() as conexao:
            conexao.start_transaction(readonly=True)
            with conexao.cursor(dictionary=True) as cursor:
                return self._buscar_pedido_por_cursor(cursor, pedido_id)

    def aceitar_pedido(self, pedido_id: int) -> dict[str, Any]:
        with conectar() as conexao:
            conexao.start_transaction()
            try:
                with conexao.cursor(dictionary=True) as cursor:
                    cursor.execute(
                        """
                        SELECT id, data_hora, situacao, valor_total, observacao
                        FROM pedidos
                        WHERE id = %s
                        FOR UPDATE
                        """,
                        (pedido_id,),
                    )
                    pedido_row = cursor.fetchone()
                    if not pedido_row:
                        raise ErroRecursoNaoEncontrado(f"Pedido {pedido_id} não encontrado")
                    if pedido_row["situacao"] != "aguardando aceite":
                        raise ErroConflitoNegocio("O pedido não está aguardando aceite")

                    # 1. Confirmar saída dos pacotes reservados.
                    cursor.execute(
                        """
                        SELECT
                            ip.id AS item_pacote_id,
                            ip.opcao_pacote_id,
                            op.produto_id,
                            ip.quantidade_pacotes,
                            rp.id AS reserva_id,
                            rp.quantidade AS quantidade_reservada,
                            rp.situacao AS reserva_situacao
                        FROM itens_pacote_pedido ip
                        JOIN opcoes_pacote op ON op.id = ip.opcao_pacote_id
                        LEFT JOIN reservas_pacotes rp ON rp.item_pacote_id = ip.id
                        WHERE ip.pedido_id = %s
                        FOR UPDATE
                        """,
                        (pedido_id,),
                    )
                    itens_pacote = cursor.fetchall()

                    totais_pacote: dict[int, tuple[int, int]] = {}
                    reservas_pacote_ids: list[int] = []
                    for item in itens_pacote:
                        if item["reserva_id"] is None or item["reserva_situacao"] != "ativa":
                            raise ErroConflitoNegocio(
                                "Reserva de pacotes insuficiente ou inativa para o pedido"
                            )
                        qtd = int(item["quantidade_reservada"])
                        op_id = int(item["opcao_pacote_id"])
                        prod_id = int(item["produto_id"])
                        atual_qtd, _ = totais_pacote.get(op_id, (0, prod_id))
                        totais_pacote[op_id] = (atual_qtd + qtd, prod_id)
                        reservas_pacote_ids.append(int(item["reserva_id"]))

                    for op_id in sorted(totais_pacote):
                        qtd_saida, prod_id = totais_pacote[op_id]
                        cursor.execute(
                            """
                            SELECT quantidade
                            FROM estoque_pacotes
                            WHERE opcao_pacote_id = %s
                            FOR UPDATE
                            """,
                            (op_id,),
                        )
                        linha_est = cursor.fetchone()
                        saldo_atual = int(linha_est["quantidade"]) if linha_est else 0
                        if saldo_atual < qtd_saida:
                            raise ErroConflitoNegocio(
                                "Estoque físico de pacotes insuficiente para aceitar o pedido"
                            )
                        cursor.execute(
                            """
                            UPDATE estoque_pacotes
                            SET quantidade = %s
                            WHERE opcao_pacote_id = %s
                            """,
                            (saldo_atual - qtd_saida, op_id),
                        )
                        self._registrar_movimentacao(
                            cursor,
                            tipo="saida_pacotes_reservados",
                            produto_id=prod_id,
                            opcao_pacote_id=op_id,
                            variacao_pacotes=-qtd_saida,
                            variacao_unidades=0,
                            motivo=f"Aceite do pedido #{pedido_id}",
                            pedido_id=pedido_id,
                        )

                    for reserva_id in reservas_pacote_ids:
                        cursor.execute(
                            """
                            UPDATE reservas_pacotes
                            SET situacao = 'confirmada'
                            WHERE id = %s
                            """,
                            (reserva_id,),
                        )

                    # 2. Confirmar saída das unidades reservadas (combos), se existirem.
                    self._aceitar_reservas_combos(cursor, pedido_id)

                    cursor.execute(
                        "UPDATE pedidos SET situacao = 'aceito' WHERE id = %s",
                        (pedido_id,),
                    )
                    pedido_atualizado = self._buscar_pedido_por_cursor(cursor, pedido_id)
                conexao.commit()
            except Exception:
                conexao.rollback()
                raise

        return pedido_atualizado

    def cancelar_pedido(
        self,
        pedido_id: int,
        retornar_itens_pacote_ids: list[int] | None = None,
        retornar_itens_combo_ids: list[int] | None = None,
    ) -> dict[str, Any]:
        with conectar() as conexao:
            conexao.start_transaction()
            try:
                with conexao.cursor(dictionary=True) as cursor:
                    cursor.execute(
                        """
                        SELECT id, data_hora, situacao, valor_total, observacao
                        FROM pedidos
                        WHERE id = %s
                        FOR UPDATE
                        """,
                        (pedido_id,),
                    )
                    pedido_row = cursor.fetchone()
                    if not pedido_row:
                        raise ErroRecursoNaoEncontrado(f"Pedido {pedido_id} não encontrado")

                    situacao_atual = pedido_row["situacao"]
                    if situacao_atual == "cancelado":
                        raise ErroConflitoNegocio("O pedido já está cancelado")

                    if situacao_atual == "aguardando aceite":
                        cursor.execute(
                            """
                            UPDATE reservas_pacotes rp
                            JOIN itens_pacote_pedido ip ON ip.id = rp.item_pacote_id
                            SET rp.situacao = 'liberada'
                            WHERE ip.pedido_id = %s AND rp.situacao = 'ativa'
                            """,
                            (pedido_id,),
                        )
                        self._liberar_reservas_combos(cursor, pedido_id)
                        cursor.execute(
                            "UPDATE pedidos SET situacao = 'cancelado' WHERE id = %s",
                            (pedido_id,),
                        )
                    elif situacao_atual == "aceito":
                        if retornar_itens_pacote_ids is None and retornar_itens_combo_ids is None:
                            raise ErroConflitoNegocio(
                                "Somente pedidos aguardando aceite podem ser cancelados "
                                "diretamente. Para cancelar um pedido aceito, informe "
                                "retornar_itens_pacote_ids e/ou retornar_itens_combo_ids."
                            )
                        self._processar_devolucoes_cancelamento_aceito(
                            cursor,
                            pedido_id,
                            retornar_itens_pacote_ids or [],
                            retornar_itens_combo_ids or [],
                        )
                        cursor.execute(
                            "UPDATE pedidos SET situacao = 'cancelado' WHERE id = %s",
                            (pedido_id,),
                        )
                    else:
                        raise ErroConflitoNegocio(
                            f"Não é possível cancelar um pedido com situação '{situacao_atual}'"
                        )

                    pedido_atualizado = self._buscar_pedido_por_cursor(cursor, pedido_id)
                conexao.commit()
            except Exception:
                conexao.rollback()
                raise

        return pedido_atualizado

    # ====================== MÉTODOS AUXILIARES ========================

    def _carregar_opcao_com_bloqueio(
        self, cursor: Any, opcao_pacote_id: int
    ) -> dict[str, Any]:
        cursor.execute(
            """
            SELECT
                op.id,
                op.produto_id,
                op.unidades_por_pacote,
                op.preco,
                op.ativo AS opcao_ativo,
                p.nome AS nome_produto,
                p.descricao AS descricao_produto,
                p.ativo AS produto_ativo,
                p.para_fritura,
                p.categoria_id,
                c.nome AS categoria_nome,
                c.descricao AS categoria_descricao,
                c.ativo AS categoria_ativo
            FROM opcoes_pacote op
            JOIN produtos p ON p.id = op.produto_id
            JOIN categorias c ON c.id = p.categoria_id
            WHERE op.id = %s
            """,
            (opcao_pacote_id,),
        )
        linha = cursor.fetchone()
        if not linha:
            raise ErroRecursoNaoEncontrado(
                f"Opção de pacote {opcao_pacote_id} não encontrada"
            )

        cursor.execute(
            """
            SELECT quantidade
            FROM estoque_pacotes
            WHERE opcao_pacote_id = %s
            FOR UPDATE
            """,
            (opcao_pacote_id,),
        )
        linha_estoque = cursor.fetchone()
        estoque_total = int(linha_estoque["quantidade"]) if linha_estoque else 0

        cursor.execute(
            """
            SELECT COALESCE(SUM(rp.quantidade), 0) AS reservado
            FROM reservas_pacotes rp
            JOIN itens_pacote_pedido ip ON ip.id = rp.item_pacote_id
            WHERE ip.opcao_pacote_id = %s AND rp.situacao = 'ativa'
            """,
            (opcao_pacote_id,),
        )
        linha_reserva = cursor.fetchone()
        estoque_reservado = int(linha_reserva["reservado"] or 0) if linha_reserva else 0

        return {
            "id": int(linha["id"]),
            "produto_id": int(linha["produto_id"]),
            "unidades_por_pacote": int(linha["unidades_por_pacote"]),
            "preco": _para_decimal(linha["preco"]),
            "opcao_ativo": bool(linha["opcao_ativo"]),
            "nome_produto": linha["nome_produto"],
            "descricao_produto": linha["descricao_produto"] or "",
            "produto_ativo": bool(linha["produto_ativo"]),
            "para_fritura": bool(linha["para_fritura"]),
            "categoria_id": int(linha["categoria_id"]),
            "categoria_nome": linha["categoria_nome"],
            "categoria_descricao": linha["categoria_descricao"] or "",
            "categoria_ativo": bool(linha["categoria_ativo"]),
            "estoque_total": estoque_total,
            "estoque_reservado": estoque_reservado,
        }

    def _carregar_produto_unidades_com_bloqueio(
        self, cursor: Any, produto_id: int
    ) -> dict[str, Any]:
        cursor.execute(
            """
            SELECT
                p.id AS produto_id,
                p.nome AS nome_produto,
                p.descricao AS descricao_produto,
                p.ativo AS produto_ativo,
                p.para_fritura,
                p.categoria_id,
                c.nome AS categoria_nome,
                c.descricao AS categoria_descricao,
                c.ativo AS categoria_ativo
            FROM produtos p
            JOIN categorias c ON c.id = p.categoria_id
            WHERE p.id = %s
            """,
            (produto_id,),
        )
        linha = cursor.fetchone()
        if not linha:
            raise ErroRecursoNaoEncontrado(f"Produto {produto_id} não encontrado")

        cursor.execute(
            """
            SELECT quantidade
            FROM estoque_unidades
            WHERE produto_id = %s
            FOR UPDATE
            """,
            (produto_id,),
        )
        linha_est = cursor.fetchone()
        unidades_total = int(linha_est["quantidade"]) if linha_est else 0

        cursor.execute(
            """
            SELECT COALESCE(SUM(ru.quantidade), 0) AS reservado
            FROM reservas_unidades ru
            JOIN escolhas_combo ec ON ec.id = ru.escolha_combo_id
            WHERE ec.produto_id = %s AND ru.situacao = 'ativa'
            """,
            (produto_id,),
        )
        linha_res = cursor.fetchone()
        unidades_reservadas = int(linha_res["reservado"] or 0) if linha_res else 0

        return {
            "produto_id": int(linha["produto_id"]),
            "nome_produto": linha["nome_produto"],
            "descricao_produto": linha["descricao_produto"] or "",
            "produto_ativo": bool(linha["produto_ativo"]),
            "para_fritura": bool(linha["para_fritura"]),
            "categoria_id": int(linha["categoria_id"]),
            "categoria_nome": linha["categoria_nome"],
            "categoria_descricao": linha["categoria_descricao"] or "",
            "categoria_ativo": bool(linha["categoria_ativo"]),
            "unidades_total": unidades_total,
            "unidades_reservadas": unidades_reservadas,
        }

    def _hidratar_estoque_opcao(
        self,
        info: dict[str, Any],
        unidades_atuais: int = 0,
    ) -> EstoqueService:
        categorias_srv = CategoriaService()
        produtos_srv = ProdutoService(categorias_srv)
        opcoes_srv = OpcaoPacoteService(produtos_srv)
        estoque_srv = EstoqueService(opcoes_srv)

        cat = Categoria(info["categoria_nome"], info["categoria_descricao"])
        categorias_srv.categorias[info["categoria_id"]] = cat

        produto = Produto(
            info["nome_produto"],
            info["descricao_produto"],
            cat,
            para_fritura=info["para_fritura"],
        )
        produtos_srv.produtos[info["produto_id"]] = produto

        opcao = OpcaoPacote(produto, info["unidades_por_pacote"], info["preco"])
        opcoes_srv.opcoes[info["id"]] = opcao

        estoque_srv._pacotes_fechados[info["id"]] = info["estoque_total"]
        estoque_srv._pacotes_reservados[info["id"]] = info["estoque_reservado"]
        estoque_srv._unidades_fritura[produto] = unidades_atuais
        return estoque_srv

    def _registrar_entidades_opcao(
        self,
        info: dict[str, Any],
        categorias_srv: CategoriaService,
        produtos_srv: ProdutoService,
        opcoes_srv: OpcaoPacoteService,
        estoque_srv: EstoqueService,
        categorias_para_desativar: set[int],
        produtos_para_desativar: set[int],
        opcoes_para_desativar: set[int],
    ) -> None:
        cat_id = info["categoria_id"]
        if cat_id not in categorias_srv.categorias:
            categorias_srv.categorias[cat_id] = Categoria(
                info["categoria_nome"], info["categoria_descricao"]
            )
            if not info["categoria_ativo"]:
                categorias_para_desativar.add(cat_id)

        prod_id = info["produto_id"]
        if prod_id not in produtos_srv.produtos:
            produtos_srv.produtos[prod_id] = Produto(
                info["nome_produto"],
                info["descricao_produto"],
                categorias_srv.categorias[cat_id],
                para_fritura=info["para_fritura"],
            )
            if not info["produto_ativo"]:
                produtos_para_desativar.add(prod_id)

        op_id = info["id"]
        if op_id not in opcoes_srv.opcoes:
            opcoes_srv.opcoes[op_id] = OpcaoPacote(
                produtos_srv.produtos[prod_id],
                info["unidades_por_pacote"],
                info["preco"],
            )
            if not info["opcao_ativo"]:
                opcoes_para_desativar.add(op_id)

        estoque_srv._pacotes_fechados[op_id] = info["estoque_total"]
        estoque_srv._pacotes_reservados[op_id] = info["estoque_reservado"]

    def _registrar_entidade_produto_unidades(
        self,
        info: dict[str, Any],
        categorias_srv: CategoriaService,
        produtos_srv: ProdutoService,
        estoque_srv: EstoqueService,
        categorias_para_desativar: set[int],
        produtos_para_desativar: set[int],
    ) -> None:
        cat_id = info["categoria_id"]
        if cat_id not in categorias_srv.categorias:
            categorias_srv.categorias[cat_id] = Categoria(
                info["categoria_nome"], info["categoria_descricao"]
            )
            if not info["categoria_ativo"]:
                categorias_para_desativar.add(cat_id)

        prod_id = info["produto_id"]
        if prod_id not in produtos_srv.produtos:
            produtos_srv.produtos[prod_id] = Produto(
                info["nome_produto"],
                info["descricao_produto"],
                categorias_srv.categorias[cat_id],
                para_fritura=info["para_fritura"],
            )
            if not info["produto_ativo"]:
                produtos_para_desativar.add(prod_id)

        produto = produtos_srv.produtos[prod_id]
        estoque_srv._unidades_fritura[produto] = info["unidades_total"]
        estoque_srv._unidades_fritura_reservadas[produto] = info["unidades_reservadas"]

    def _registrar_movimentacao(
        self,
        cursor: Any,
        *,
        tipo: str,
        produto_id: int | None = None,
        opcao_pacote_id: int | None = None,
        variacao_pacotes: int = 0,
        variacao_unidades: int = 0,
        motivo: str = "",
        pedido_id: int | None = None,
    ) -> None:
        try:
            cursor.execute(
                """
                INSERT INTO movimentacoes_estoque (
                    tipo,
                    produto_id,
                    opcao_pacote_id,
                    variacao_pacotes,
                    variacao_unidades,
                    motivo,
                    pedido_id
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    tipo,
                    produto_id,
                    opcao_pacote_id,
                    variacao_pacotes,
                    variacao_unidades,
                    motivo[:500],
                    pedido_id,
                ),
            )
        except mysql.connector.Error as erro:
            if not _tabela_inexistente(erro):
                raise

    def _buscar_pedido_por_cursor(self, cursor: Any, pedido_id: int) -> dict[str, Any]:
        cursor.execute(
            """
            SELECT id, data_hora, situacao, valor_total, observacao
            FROM pedidos
            WHERE id = %s
            """,
            (pedido_id,),
        )
        linha = cursor.fetchone()
        if not linha:
            raise ErroRecursoNaoEncontrado(f"Pedido {pedido_id} não encontrado")
        return self._montar_pedidos_com_itens(cursor, [linha])[0]

    def _montar_pedidos_com_itens(
        self, cursor: Any, linhas_pedidos: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        if not linhas_pedidos:
            return []

        ids = [int(p["id"]) for p in linhas_pedidos]
        placeholders = ", ".join(["%s"] * len(ids))

        # Itens de pacote + situação da reserva.
        cursor.execute(
            f"""
            SELECT
                ip.id,
                ip.pedido_id,
                ip.opcao_pacote_id,
                ip.nome_produto,
                ip.unidades_por_pacote,
                ip.quantidade_pacotes,
                ip.preco_unitario,
                rp.situacao AS reserva_situacao
            FROM itens_pacote_pedido ip
            LEFT JOIN reservas_pacotes rp ON rp.item_pacote_id = ip.id
            WHERE ip.pedido_id IN ({placeholders})
            ORDER BY ip.id
            """,
            tuple(ids),
        )
        pacotes_por_pedido: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for item in cursor.fetchall():
            preco_unit = _para_decimal(item["preco_unitario"])
            qtd = int(item["quantidade_pacotes"])
            pacotes_por_pedido[int(item["pedido_id"])].append({
                "id": int(item["id"]),
                "opcao_pacote_id": int(item["opcao_pacote_id"]),
                "nome_produto": item["nome_produto"],
                "unidades_por_pacote": int(item["unidades_por_pacote"]),
                "quantidade_pacotes": qtd,
                "preco_unitario": preco_unit,
                "subtotal": preco_unit * qtd,
                "reserva_situacao": item["reserva_situacao"],
            })

        # Itens de combo + escolhas (caso existam as tabelas).
        combos_por_pedido: dict[int, list[dict[str, Any]]] = defaultdict(list)
        try:
            cursor.execute(
                f"""
                SELECT id, pedido_id, combo_id, nome_combo, quantidade_total, preco
                FROM itens_combo_pedido
                WHERE pedido_id IN ({placeholders})
                ORDER BY id
                """,
                tuple(ids),
            )
            itens_combo_rows = cursor.fetchall()
            if itens_combo_rows:
                combo_item_ids = [int(r["id"]) for r in itens_combo_rows]
                ph_combos = ", ".join(["%s"] * len(combo_item_ids))
                cursor.execute(
                    f"""
                    SELECT
                        ec.id,
                        ec.item_combo_id,
                        ec.produto_id,
                        ec.nome_produto,
                        ec.quantidade,
                        ru.situacao AS reserva_situacao
                    FROM escolhas_combo ec
                    LEFT JOIN reservas_unidades ru ON ru.escolha_combo_id = ec.id
                    WHERE ec.item_combo_id IN ({ph_combos})
                    ORDER BY ec.id
                    """,
                    tuple(combo_item_ids),
                )
                escolhas_por_item: dict[int, list[dict[str, Any]]] = defaultdict(list)
                for esc in cursor.fetchall():
                    escolhas_por_item[int(esc["item_combo_id"])].append({
                        "id": int(esc["id"]),
                        "produto_id": int(esc["produto_id"]),
                        "nome_produto": esc["nome_produto"],
                        "quantidade": int(esc["quantidade"]),
                        "reserva_situacao": esc["reserva_situacao"],
                    })

                for row in itens_combo_rows:
                    item_id = int(row["id"])
                    combos_por_pedido[int(row["pedido_id"])].append({
                        "id": item_id,
                        "combo_id": int(row["combo_id"]),
                        "nome_combo": row["nome_combo"],
                        "quantidade_total": int(row["quantidade_total"]),
                        "preco": _para_decimal(row["preco"]),
                        "escolhas": escolhas_por_item.get(item_id, []),
                    })
        except mysql.connector.Error as erro:
            if not _tabela_inexistente(erro):
                raise

        pedidos = []
        for row in linhas_pedidos:
            pid = int(row["id"])
            data_hora = row["data_hora"]
            if isinstance(data_hora, str):
                data_hora = datetime.fromisoformat(data_hora)
            pedidos.append({
                "id": pid,
                "data_hora": data_hora,
                "situacao": row["situacao"],
                "valor_total": _para_decimal(row["valor_total"]),
                "observacao": row["observacao"] or "",
                "itens_pacote": pacotes_por_pedido.get(pid, []),
                "itens_combo": combos_por_pedido.get(pid, []),
            })
        return pedidos

    def _aceitar_reservas_combos(self, cursor: Any, pedido_id: int) -> None:
        try:
            cursor.execute(
                """
                SELECT
                    ec.produto_id,
                    ru.id AS reserva_id,
                    ru.quantidade AS quantidade_reservada,
                    ru.situacao AS reserva_situacao
                FROM itens_combo_pedido ic
                JOIN escolhas_combo ec ON ec.item_combo_id = ic.id
                LEFT JOIN reservas_unidades ru ON ru.escolha_combo_id = ec.id
                WHERE ic.pedido_id = %s
                FOR UPDATE
                """,
                (pedido_id,),
            )
        except mysql.connector.Error as erro:
            if _tabela_inexistente(erro):
                return
            raise

        escolhas = cursor.fetchall()
        if not escolhas:
            return

        totais_unidades: dict[int, int] = defaultdict(int)
        reservas_ids: list[int] = []
        for item in escolhas:
            if item["reserva_id"] is None or item["reserva_situacao"] != "ativa":
                raise ErroConflitoNegocio(
                    "Reserva de unidades insuficiente ou inativa para o pedido"
                )
            totais_unidades[int(item["produto_id"])] += int(item["quantidade_reservada"])
            reservas_ids.append(int(item["reserva_id"]))

        for prod_id in sorted(totais_unidades):
            qtd_saida = totais_unidades[prod_id]
            cursor.execute(
                """
                SELECT quantidade
                FROM estoque_unidades
                WHERE produto_id = %s
                FOR UPDATE
                """,
                (prod_id,),
            )
            linha_est = cursor.fetchone()
            saldo = int(linha_est["quantidade"]) if linha_est else 0
            if saldo < qtd_saida:
                raise ErroConflitoNegocio(
                    "Estoque físico de unidades insuficiente para aceitar o pedido"
                )
            cursor.execute(
                "UPDATE estoque_unidades SET quantidade = %s WHERE produto_id = %s",
                (saldo - qtd_saida, prod_id),
            )
            self._registrar_movimentacao(
                cursor,
                tipo="saida_unidades_reservadas",
                produto_id=prod_id,
                variacao_pacotes=0,
                variacao_unidades=-qtd_saida,
                motivo=f"Aceite do pedido #{pedido_id}",
                pedido_id=pedido_id,
            )

        for reserva_id in reservas_ids:
            cursor.execute(
                "UPDATE reservas_unidades SET situacao = 'confirmada' WHERE id = %s",
                (reserva_id,),
            )

    def _liberar_reservas_combos(self, cursor: Any, pedido_id: int) -> None:
        try:
            cursor.execute(
                """
                UPDATE reservas_unidades ru
                JOIN escolhas_combo ec ON ec.id = ru.escolha_combo_id
                JOIN itens_combo_pedido ic ON ic.id = ec.item_combo_id
                SET ru.situacao = 'liberada'
                WHERE ic.pedido_id = %s AND ru.situacao = 'ativa'
                """,
                (pedido_id,),
            )
        except mysql.connector.Error as erro:
            if not _tabela_inexistente(erro):
                raise

    def _processar_devolucoes_cancelamento_aceito(
        self,
        cursor: Any,
        pedido_id: int,
        retornar_itens_pacote_ids: list[int],
        retornar_itens_combo_ids: list[int],
    ) -> None:
        if len(set(retornar_itens_pacote_ids)) != len(retornar_itens_pacote_ids):
            raise ValueError("O mesmo item de pacote não pode retornar duas vezes")
        if len(set(retornar_itens_combo_ids)) != len(retornar_itens_combo_ids):
            raise ValueError("O mesmo item de combo não pode retornar duas vezes")

        if retornar_itens_pacote_ids:
            cursor.execute(
                """
                SELECT ip.id, ip.opcao_pacote_id, op.produto_id, ip.quantidade_pacotes
                FROM itens_pacote_pedido ip
                JOIN opcoes_pacote op ON op.id = ip.opcao_pacote_id
                WHERE ip.pedido_id = %s
                """,
                (pedido_id,),
            )
            itens_map = {int(r["id"]): r for r in cursor.fetchall()}
            for item_id in retornar_itens_pacote_ids:
                if item_id not in itens_map:
                    raise ValueError(f"Item de pacote {item_id} não pertence ao pedido {pedido_id}")
                item = itens_map[item_id]
                op_id = int(item["opcao_pacote_id"])
                qtd = int(item["quantidade_pacotes"])
                cursor.execute(
                    """
                    INSERT INTO estoque_pacotes (opcao_pacote_id, quantidade)
                    VALUES (%s, %s)
                    ON DUPLICATE KEY UPDATE quantidade = quantidade + VALUES(quantidade)
                    """,
                    (op_id, qtd),
                )
                self._registrar_movimentacao(
                    cursor,
                    tipo="devolucao_pacotes",
                    produto_id=int(item["produto_id"]),
                    opcao_pacote_id=op_id,
                    variacao_pacotes=qtd,
                    variacao_unidades=0,
                    motivo=f"Devolução no cancelamento do pedido #{pedido_id}",
                    pedido_id=pedido_id,
                )

        if retornar_itens_combo_ids:
            cursor.execute(
                """
                SELECT ic.id AS item_combo_id, ec.produto_id, ec.quantidade
                FROM itens_combo_pedido ic
                JOIN escolhas_combo ec ON ec.item_combo_id = ic.id
                WHERE ic.pedido_id = %s
                """,
                (pedido_id,),
            )
            escolhas_por_combo: dict[int, list[dict[str, Any]]] = defaultdict(list)
            for row in cursor.fetchall():
                escolhas_por_combo[int(row["item_combo_id"])].append(row)

            for item_combo_id in retornar_itens_combo_ids:
                if item_combo_id not in escolhas_por_combo:
                    raise ValueError(
                        f"Item de combo {item_combo_id} não pertence ao pedido {pedido_id}"
                    )
                for esc in escolhas_por_combo[item_combo_id]:
                    prod_id = int(esc["produto_id"])
                    qtd = int(esc["quantidade"])
                    cursor.execute(
                        """
                        INSERT INTO estoque_unidades (produto_id, quantidade)
                        VALUES (%s, %s)
                        ON DUPLICATE KEY UPDATE quantidade = quantidade + VALUES(quantidade)
                        """,
                        (prod_id, qtd),
                    )
                    self._registrar_movimentacao(
                        cursor,
                        tipo="devolucao_unidades",
                        produto_id=prod_id,
                        variacao_pacotes=0,
                        variacao_unidades=qtd,
                        motivo=f"Devolução no cancelamento do pedido #{pedido_id}",
                        pedido_id=pedido_id,
                    )


if __name__ == "__main__":
    try:
        resultado = RepositorioMySQL().verificar_estrutura()
    except ErroBanco as erro:
        raise SystemExit(str(erro))
    except mysql.connector.Error as erro:
        raise SystemExit(f"Falha ao consultar a estrutura do MySQL ({erro.errno}).")

    print(f"Banco selecionado: {resultado['banco']}")
    print(f"Tabelas encontradas ({len(resultado['tabelas'])}): {', '.join(resultado['tabelas'])}")
    if resultado["pendencias"]:
        for pendencia in resultado["pendencias"]:
            print("-", pendencia)
        raise SystemExit(1)
    print("As sete tabelas de pacotes têm as colunas e os seis vínculos esperados.")
