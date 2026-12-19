import unittest

from models.item_pacote import ItemPacote
from models.pedido import Pedido
from services.estoque_service import EstoqueService
from services.opcao_pacote_service import OpcaoPacoteService
from services.pedido_service import PedidoService
from services.produto_service import ProdutoService


class TesteEnvioPedido(unittest.TestCase):
    def preparar_pedido(self, quantidade):
        produtos = ProdutoService()
        codigo_produto = produtos.cadastrar("Coxinha")
        pacotes = OpcaoPacoteService(produtos)
        codigo_pacote = pacotes.cadastrar(codigo_produto, 25, "12.00")
        estoque = EstoqueService(pacotes)
        estoque.entrada_pacotes(codigo_pacote, 3)
        pedido = Pedido()
        pedido.adicionar_pacote(ItemPacote(pacotes.buscar(codigo_pacote), quantidade))
        return estoque, codigo_pacote, pedido, PedidoService(estoque)

    def test_envio_reserva_pacotes_sem_descontar_estoque_fisico(self):
        produtos = ProdutoService()
        codigo_produto = produtos.cadastrar("Coxinha")

        pacotes = OpcaoPacoteService(produtos)
        codigo_pacote = pacotes.cadastrar(codigo_produto, 25, "12.00")

        estoque = EstoqueService(pacotes)
        estoque.entrada_pacotes(codigo_pacote, 3)

        pedido = Pedido()
        pedido.adicionar_pacote(ItemPacote(pacotes.buscar(codigo_pacote), 2))
        servico_pedidos = PedidoService(estoque)

        servico_pedidos.enviar(pedido)

        self.assertEqual(pedido.situacao, "aguardando aceite")
        self.assertEqual(estoque.consultar_pacotes(codigo_pacote), 3)
        self.assertEqual(estoque.consultar_pacotes_reservados(codigo_pacote), 2)
        self.assertEqual(estoque.consultar_pacotes_disponiveis(codigo_pacote), 1)

    def test_envio_reserva_todo_estoque_disponivel(self):
        estoque, codigo, pedido, servico = self.preparar_pedido(3)

        servico.enviar(pedido)

        self.assertEqual(pedido.situacao, "aguardando aceite")
        self.assertEqual(estoque.consultar_pacotes(codigo), 3)
        self.assertEqual(estoque.consultar_pacotes_reservados(codigo), 3)
        self.assertEqual(estoque.consultar_pacotes_disponiveis(codigo), 0)

    def test_envio_com_estoque_insuficiente_nao_cria_reserva(self):
        estoque, codigo, pedido, servico = self.preparar_pedido(4)

        with self.assertRaisesRegex(ValueError, "Pacotes disponíveis insuficientes"):
            servico.enviar(pedido)

        self.assertEqual(pedido.situacao, "rascunho")
        self.assertIsNone(pedido.codigo)
        self.assertEqual(estoque.consultar_pacotes(codigo), 3)
        self.assertEqual(estoque.consultar_pacotes_reservados(codigo), 0)
        self.assertEqual(estoque.consultar_pacotes_disponiveis(codigo), 3)

    def test_cancelamento_antes_do_aceite_libera_reserva(self):
        estoque, codigo, pedido, servico = self.preparar_pedido(2)
        servico.enviar(pedido)

        servico.cancelar(pedido)

        self.assertEqual(pedido.situacao, "cancelado")
        self.assertEqual(estoque.consultar_pacotes(codigo), 3)
        self.assertEqual(estoque.consultar_pacotes_reservados(codigo), 0)
        self.assertEqual(estoque.consultar_pacotes_disponiveis(codigo), 3)

    def test_cancelar_um_pedido_preserva_reserva_do_outro(self):
        produtos = ProdutoService()
        codigo_produto = produtos.cadastrar("Coxinha")
        pacotes = OpcaoPacoteService(produtos)
        codigo = pacotes.cadastrar(codigo_produto, 25, "12.00")
        estoque = EstoqueService(pacotes)
        estoque.entrada_pacotes(codigo, 10)
        servico = PedidoService(estoque)

        pedido_a = Pedido()
        pedido_a.adicionar_pacote(ItemPacote(pacotes.buscar(codigo), 3))
        pedido_b = Pedido()
        pedido_b.adicionar_pacote(ItemPacote(pacotes.buscar(codigo), 2))
        servico.enviar(pedido_a)
        servico.enviar(pedido_b)

        servico.cancelar(pedido_a)

        self.assertEqual(pedido_a.situacao, "cancelado")
        self.assertEqual(pedido_b.situacao, "aguardando aceite")
        self.assertEqual(estoque.consultar_pacotes(codigo), 10)
        self.assertEqual(estoque.consultar_pacotes_reservados(codigo), 2)
        self.assertEqual(estoque.consultar_pacotes_disponiveis(codigo), 8)

    def test_aceite_desconta_estoque_e_encerra_reserva(self):
        estoque, codigo, pedido, servico = self.preparar_pedido(2)
        servico.enviar(pedido)

        servico.aceitar(pedido)

        self.assertEqual(pedido.situacao, "aceito")
        self.assertEqual(estoque.consultar_pacotes(codigo), 1)
        self.assertEqual(estoque.consultar_pacotes_reservados(codigo), 0)
        self.assertEqual(estoque.consultar_pacotes_disponiveis(codigo), 1)
        self.assertEqual(estoque.listar_historico()[-1]["codigo_pedido"], pedido.codigo)


if __name__ == "__main__":
    unittest.main()
