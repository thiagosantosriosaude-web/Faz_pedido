import unittest

from models.combo import Combo
from models.item_combo import ItemCombo
from models.item_pacote import ItemPacote
from models.pedido import Pedido
from services.estoque_service import EstoqueService
from services.opcao_pacote_service import OpcaoPacoteService
from services.pedido_service import PedidoService
from services.produto_service import ProdutoService


class TestePedidoMisto(unittest.TestCase):
    def test_cancelamento_devolve_pacote_mas_nao_combo_preparado(self):
        produtos = ProdutoService()
        codigo_produto = produtos.cadastrar("Coxinha")
        produto = produtos.buscar(codigo_produto)

        pacotes = OpcaoPacoteService(produtos)
        codigo_pacote = pacotes.cadastrar(codigo_produto, 25, "12.00")
        estoque = EstoqueService(pacotes)
        estoque.entrada_pacotes(codigo_pacote, 3)
        estoque.abrir_pacote(codigo_pacote)

        item_combo = ItemCombo(Combo("10 salgados", 10, "7.00"))
        item_combo.adicionar_produto(produto, 10)
        pedido = Pedido()
        pedido.adicionar_combo(item_combo)
        pedido.adicionar_pacote(ItemPacote(pacotes.buscar(codigo_pacote), 1))

        servico = PedidoService(estoque)
        servico.enviar(pedido)
        servico.aceitar(pedido)
        servico.cancelar_aceito(pedido, pacotes_retornar=[0])

        self.assertEqual(pedido.situacao, "cancelado")
        self.assertEqual(estoque.consultar_pacotes(codigo_pacote), 2)
        self.assertEqual(estoque.consultar_unidades_fritura(codigo_produto), 15)
        self.assertEqual(estoque.consultar_pacotes_reservados(codigo_pacote), 0)
        self.assertEqual(estoque.consultar_unidades_reservadas(codigo_produto), 0)
        devolucao = estoque.listar_historico()[-1]
        self.assertEqual(devolucao["tipo"], "devolucao_pacotes")
        self.assertEqual(devolucao["codigo_pedido"], pedido.codigo)


if __name__ == "__main__":
    unittest.main()
