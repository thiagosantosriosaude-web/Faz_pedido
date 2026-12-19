from models.categoria import Categoria


class CategoriaService:
    def __init__(self):
        self.categorias = {}
        self._proximo_codigo = 1

    def cadastrar(self, nome, descricao=""):
        categoria = Categoria(nome, descricao)
        if self.nome_ja_existe(categoria.nome):
            raise ValueError("Nome de categoria já cadastrado")

        codigo = self._proximo_codigo
        self.categorias[codigo] = categoria
        self._proximo_codigo += 1
        return codigo

    def buscar(self, codigo):
        if codigo not in self.categorias:
            raise ValueError("Categoria não encontrada")
        return self.categorias[codigo]

    def listar(self):
        return list(self.categorias.items())

    def alterar_nome(self, codigo, novo_nome):
        categoria = self.buscar(codigo)
        if isinstance(novo_nome, str) and self.nome_ja_existe(novo_nome, codigo):
            raise ValueError("Nome de categoria já cadastrado")
        categoria.nome = novo_nome
        return categoria

    def nome_ja_existe(self, nome, ignorar_codigo=None):
        normalizado = nome.strip().casefold()
        return any(
            categoria.nome.strip().casefold() == normalizado
            and codigo != ignorar_codigo
            for codigo, categoria in self.categorias.items()
        )
