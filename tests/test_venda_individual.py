import unittest
from contextlib import redirect_stdout
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from main import Aplicacao
from models.combo import Combo
from models.item_combo import ItemCombo
from models.item_individual import ItemIndividual
from models.item_pacote import ItemPacote
from models.pedido import Pedido


class TesteVendaIndividual(unittest.TestCase):
    def setUp(self):
        self.app = Aplicacao(carregar_exemplos=False)
        self.categoria = self.app.categorias.cadastrar("  Bebidas ")
        self.estoque = self.app.estoque
        self.produto = self.app.produtos.cadastrar("Guaraná", codigo_categoria=self.categoria)
        self.lata = self.app.variacoes.cadastrar(self.produto, "350 ml", "4.90")
        self.garrafa = self.app.variacoes.cadastrar(self.produto, "2 L", "12.00")
        self.estoque.entrada_variacao(self.lata, 5)
        self.estoque.entrada_variacao(self.garrafa, 2)
        self.opcao = self.app.variacoes.buscar(self.lata)
        self.pedido = Pedido()
        self.pedido.adicionar_individual(ItemIndividual(self.opcao, 2))

    def test_validacoes(self):
        for nome in ("", "   ", 123, " BEBIDAS "):
            with self.assertRaises(ValueError):
                self.app.categorias.cadastrar(nome)
        for tamanho, preco in [("350 ML", 5), ("", 1), ("1 L", -1), ("1 L", "1.001")]:
            with self.assertRaises(ValueError):
                self.app.variacoes.cadastrar(self.produto, tamanho, preco)
        with self.assertRaises(ValueError):
            self.app.pacotes.cadastrar(self.produto, 10, 20)
        with self.assertRaises(ValueError):
            ItemCombo(Combo("Combo", 1, 5)).adicionar_produto(self.opcao.produto, 1)

    def test_categoria_compartilhada_e_cardapio(self):
        self.app.categorias.alterar_nome(self.categoria, "Geladas")
        categoria = self.app.categorias.buscar(self.categoria)
        with redirect_stdout(StringIO()) as saida:
            self.app.cardapio()
        self.assertIn("Geladas", saida.getvalue())
        self.assertIn("Guaraná (350 ml)", saida.getvalue())
        self.assertNotIn("Para combos: Guaraná", saida.getvalue())
        categoria.desativar()
        with redirect_stdout(StringIO()) as saida:
            self.app.cardapio()
        self.assertNotIn("Guaraná", saida.getvalue())
        with self.assertRaises(ValueError):
            self.app.pedidos.enviar(self.pedido)
        categoria.ativar()
        self.app.pedidos.enviar(self.pedido)

    def test_cancelar_reserva_preserva_saldo(self):
        self.app.pedidos.enviar(self.pedido)
        self.assertEqual(self.estoque.disponivel_variacao(self.lata), 3)
        self.assertEqual(self.estoque.consultar_variacao(self.lata), 5)
        with self.assertRaises(ValueError):
            self.estoque.ajustar_variacao(self.lata, -4, "Perda")
        self.app.pedidos.cancelar(self.pedido)
        self.assertEqual(self.estoque.disponivel_variacao(self.lata), 5)

    def test_soma_repetidos_sem_reserva_parcial(self):
        self.pedido.adicionar_individual(ItemIndividual(self.app.variacoes.buscar(self.garrafa), 1))
        self.pedido.adicionar_individual(ItemIndividual(self.opcao, 4))
        with self.assertRaises(ValueError):
            self.app.pedidos.enviar(self.pedido)
        self.assertEqual(self.estoque.disponivel_variacao(self.lata), 5)
        self.assertEqual(self.estoque.disponivel_variacao(self.garrafa), 2)

    def test_misto_com_devolucao_seletiva(self):
        categoria = self.app.categorias.cadastrar("Salgados")
        codigo = self.app.produtos.cadastrar("Quibe", codigo_categoria=categoria, para_fritura=True)
        pacote = self.app.pacotes.cadastrar(codigo, 25, 12)
        self.estoque.entrada_pacotes(pacote, 2)
        self.estoque.abrir_pacote(pacote)
        combo = ItemCombo(Combo("Combo", 10, 7))
        combo.adicionar_produto(self.app.produtos.buscar(codigo), 10)
        self.pedido.adicionar_combo(combo)
        self.pedido.adicionar_pacote(ItemPacote(self.app.pacotes.buscar(pacote), 1))
        self.opcao.preco = 6
        self.assertEqual(self.pedido.calcular_total(), Decimal("28.80"))
        self.app.pedidos.enviar(self.pedido)
        self.app.pedidos.aceitar(self.pedido)
        self.assertEqual(self.estoque.consultar_variacao(self.lata), 3)
        self.assertEqual(self.estoque.consultar_variacao(self.garrafa), 2)
        self.app.pedidos.cancelar_aceito(self.pedido, individuais_retornar=[0])
        self.assertEqual(self.estoque.consultar_variacao(self.lata), 5)
        self.assertEqual(self.estoque.consultar_pacotes(pacote), 0)
        self.assertEqual(self.estoque.consultar_unidades_fritura(codigo), 15)
        self.assertEqual(self.estoque.listar_historico()[-1]["codigo_pedido"], self.pedido.codigo)

    def test_menu_da_categoria_ao_aceite(self):
        app = Aplicacao(carregar_exemplos=False)
        entradas = [
            "3", "4", "1", "Bebidas", "", "0",
            "1", "1", "1", "2", "Suco", "", "s", "300 ml", "4,50", "0", "0",
            "2", "2", "2", "1", "10", "0",
            "1", "1", "", "3", "1", "2", "5",
            "4", "1", "s", "0", "0",
        ]
        with patch("builtins.input", side_effect=entradas), redirect_stdout(StringIO()) as saida:
            app.iniciar()
        self.assertNotIn("N?o foi poss?vel", saida.getvalue())
        self.assertIn("Total: R$ 9.00", saida.getvalue())
        self.assertEqual(app.estoque.consultar_variacao(1), 8)
