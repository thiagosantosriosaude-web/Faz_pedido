from utils.preco import validar_preco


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
