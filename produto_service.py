from produto import Produto


class ProdutoService:
    def __init__(self):
        self.produtos = {}
        self._proximo_codigo = 1

    def cadastrar(self, nome, descricao=""):
        produto = Produto(nome, descricao)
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
