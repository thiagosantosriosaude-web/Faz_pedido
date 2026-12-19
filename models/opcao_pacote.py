from models.produto import Produto
from utils.preco import validar_preco


class OpcaoPacote:
    def __init__(self, produto, quantidade, preco):
        if not isinstance(produto, Produto):
            raise ValueError("O pacote deve estar vinculado a um produto")
        if not produto.para_fritura:
            raise ValueError("Escolha um produto para fritura")
        self._produto = produto
        self.quantidade = quantidade
        self.preco = preco
        self._ativo = True

    @property
    def produto(self):
        return self._produto

    @property
    def quantidade(self):
        return self._quantidade

    @quantidade.setter
    def quantidade(self, nova_quantidade):
        if type(nova_quantidade) is not int or nova_quantidade <= 0:
            raise ValueError("A quantidade deve ser um número inteiro maior que zero")
        self._quantidade = nova_quantidade

    @property
    def preco(self):
        return self._preco

    @preco.setter
    def preco(self, novo_preco):
        self._preco = validar_preco(novo_preco)

    @property
    def ativo(self):
        return self._ativo

    def ativar(self):
        self._ativo = True

    def desativar(self):
        self._ativo = False
