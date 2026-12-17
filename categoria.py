class Categoria:
    def __init__(self, nome, descricao=""):
        self.nome = nome
        self.descricao = descricao
        self._ativo = True

    @property
    def nome(self):
        return self._nome

    @nome.setter
    def nome(self, novo_nome):
        if not isinstance(novo_nome, str) or not novo_nome.strip():
            raise ValueError("O nome da categoria é obrigatório")
        self._nome = novo_nome.strip()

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
