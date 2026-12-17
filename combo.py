from decimal import Decimal, InvalidOperation


class Combo:
    def __init__(self, nome, quantidade, preco, descricao=""):
        self.nome = nome
        self.quantidade = quantidade
        self.preco = preco
        self.descricao = descricao
        self._ativo = True

    @property
    def nome(self):
        return self._nome

    @nome.setter
    def nome(self, novo_nome):
        if not isinstance(novo_nome, str) or not novo_nome.strip():
            raise ValueError("O nome do combo é obrigatório")
        self._nome = novo_nome.strip()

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
    def descricao(self):
        return self._descricao

    @descricao.setter
    def descricao(self, nova_descricao):
        if not isinstance(nova_descricao, str):
            raise ValueError("A descrição deve ser um texto")
        self._descricao = nova_descricao.strip()

    @property
    def ativo(self):
        return self._ativo

    def ativar(self):
        self._ativo = True

    def desativar(self):
        self._ativo = False
