from models.categoria import Categoria


class Produto:
    def __init__(self, nome, descricao="", categoria=None, para_fritura=None):
        # Cadastros antigos sem categoria representam salgadinhos.
        if para_fritura is None:
            para_fritura = categoria is None
        if categoria is None:
            categoria = Categoria("Salgadinhos")
        if type(para_fritura) is not bool:
            raise ValueError("Informe se o produto é para fritura")
        self._para_fritura = para_fritura
        self.categoria = categoria
        self.nome = nome
        self.descricao = descricao
        self._ativo = True

    @property
    def categoria(self):
        return self._categoria

    @categoria.setter
    def categoria(self, valor):
        if not isinstance(valor, Categoria) or not valor.ativo:
            raise ValueError("Escolha uma categoria ativa")
        self._categoria = valor

    @property
    def para_fritura(self):
        return self._para_fritura

    @property
    def disponivel_para_venda(self):
        return self.ativo and self.categoria.ativo

    @property
    def nome(self):
        return self._nome

    @nome.setter
    def nome(self, novo_nome):
        if not isinstance(novo_nome, str) or not novo_nome.strip():
            raise ValueError("O nome do produto é obrigatório")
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
