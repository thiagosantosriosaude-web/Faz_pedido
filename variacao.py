from preco import validar_preco


class Variacao:
    """Uma opção vendida por unidade, como uma lata de 350 ml."""

    def __init__(self, produto, tamanho, preco):
        if produto.para_fritura:
            raise ValueError("Escolha um produto de venda individual")
        if not isinstance(tamanho, str) or not tamanho.strip():
            raise ValueError("Informe o tamanho ou apresentação")
        self.produto = produto
        self.tamanho = tamanho.strip()
        self.preco = preco
        self.ativo = True

    @property
    def preco(self):
        return self._preco

    @preco.setter
    def preco(self, valor):
        self._preco = validar_preco(valor)

    @property
    def disponivel_para_venda(self):
        return self.ativo and self.produto.disponivel_para_venda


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
