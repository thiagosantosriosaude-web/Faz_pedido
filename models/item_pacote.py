from models.opcao_pacote import OpcaoPacote


class ItemPacote:
    def __init__(self, opcao, quantidade):
        if not isinstance(opcao, OpcaoPacote):
            raise ValueError("Informe uma opção de pacote válida")
        if not opcao.ativo or not opcao.produto.disponivel_para_venda:
            raise ValueError("O produto ou a opção de pacote está desativado")
        if type(quantidade) is not int or quantidade <= 0:
            raise ValueError("A quantidade deve ser um número inteiro maior que zero")

        self.opcao = opcao
        self.nome_produto = opcao.produto.nome
        self.unidades_por_pacote = opcao.quantidade
        self.preco_unitario = opcao.preco
        self.quantidade = quantidade

    def calcular_subtotal(self):
        return self.preco_unitario * self.quantidade
