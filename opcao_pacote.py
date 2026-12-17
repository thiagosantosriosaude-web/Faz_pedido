from decimal import Decimal, InvalidOperation

from produto import Produto


class OpcaoPacote:
    def __init__(self, produto, quantidade, preco):
        if not isinstance(produto, Produto):
            raise ValueError("O pacote deve estar vinculado a um produto")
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
        try:
            preco = Decimal(str(novo_preco))
        except (InvalidOperation, ValueError):
            raise ValueError("O preço deve ser um número válido")
        if not preco.is_finite() or preco < 0:
            raise ValueError("O preço deve ser um número válido e não negativo")
        if preco.as_tuple().exponent < -2:
            raise ValueError("O preço deve ter no máximo duas casas decimais")
        self._preco = preco

    @property
    def ativo(self):
        return self._ativo

    def ativar(self):
        self._ativo = True

    def desativar(self):
        self._ativo = False
