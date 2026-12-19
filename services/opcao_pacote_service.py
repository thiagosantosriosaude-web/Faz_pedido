from models.opcao_pacote import OpcaoPacote


class OpcaoPacoteService:
    def __init__(self, produto_service):
        self.produto_service = produto_service
        self.opcoes = {}
        self._proximo_codigo = 1

    def cadastrar(self, codigo_produto, quantidade, preco):
        produto = self.produto_service.buscar(codigo_produto)
        opcao = OpcaoPacote(produto, quantidade, preco)
        codigo = self._proximo_codigo
        self.opcoes[codigo] = opcao
        self._proximo_codigo += 1
        return codigo

    def buscar(self, codigo):
        if codigo not in self.opcoes:
            raise ValueError("Opção de pacote não encontrada")
        return self.opcoes[codigo]

    def listar(self):
        return list(self.opcoes.items())

    def listar_por_produto(self, codigo_produto):
        produto = self.produto_service.buscar(codigo_produto)
        return [
            (codigo, opcao)
            for codigo, opcao in self.opcoes.items()
            if opcao.produto is produto
        ]
