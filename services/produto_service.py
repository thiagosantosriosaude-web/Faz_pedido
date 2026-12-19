from models.produto import Produto
from services.categoria_service import CategoriaService


class ProdutoService:
    def __init__(self, categorias=None):
        self.categorias = categorias if categorias is not None else CategoriaService()
        self._categoria_padrao = None
        if categorias is None:
            self._categoria_padrao = self.categorias.cadastrar("Salgadinhos")
        self.produtos = {}
        self._proximo_codigo = 1

    def cadastrar(self, nome, descricao="", codigo_categoria=None, para_fritura=None):
        if codigo_categoria is None:
            codigo_categoria = self._categoria_padrao
            if para_fritura is None:
                para_fritura = True
        categoria = self.categorias.buscar(codigo_categoria)
        produto = Produto(nome, descricao, categoria, para_fritura)
        if self.nome_ja_existe(produto.nome):
            raise ValueError("Nome de produto já cadastrado")

        codigo = self._proximo_codigo
        self.produtos[codigo] = produto
        self._proximo_codigo += 1
        return codigo

    def buscar(self, codigo):
        if codigo not in self.produtos:
            raise ValueError("Produto não encontrado")
        return self.produtos[codigo]

    def listar(self):
        return list(self.produtos.items())

    def listar_por_categoria(self, codigo_categoria):
        categoria = self.categorias.buscar(codigo_categoria)
        return [(codigo, produto) for codigo, produto in self.listar()
                if produto.categoria is categoria]

    def alterar_nome(self, codigo, novo_nome):
        produto = self.buscar(codigo)
        if isinstance(novo_nome, str) and self.nome_ja_existe(novo_nome, codigo):
            raise ValueError("Nome de produto já cadastrado")
        produto.nome = novo_nome
        return produto

    def nome_ja_existe(self, nome, ignorar_codigo=None):
        normalizado = nome.strip().casefold()
        return any(
            produto.nome.strip().casefold() == normalizado
            and codigo != ignorar_codigo
            for codigo, produto in self.produtos.items()
        )
