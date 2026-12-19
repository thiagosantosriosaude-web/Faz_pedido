from models.variacao import Variacao


class VariacaoService:
    def __init__(self, produtos):
        self.produtos = produtos
        self.variacoes = {}

    def cadastrar(self, codigo_produto, tamanho, preco):
        produto = self.produtos.buscar(codigo_produto)
        nova = Variacao(produto, tamanho, preco)
        for existente in self.variacoes.values():
            if existente.produto is produto and existente.tamanho.casefold() == nova.tamanho.casefold():
                raise ValueError("Essa variação já existe para o produto")
        codigo = len(self.variacoes) + 1
        self.variacoes[codigo] = nova
        return codigo

    def buscar(self, codigo):
        if codigo not in self.variacoes:
            raise ValueError("Variação não encontrada")
        return self.variacoes[codigo]

    def listar(self):
        return list(self.variacoes.items())
