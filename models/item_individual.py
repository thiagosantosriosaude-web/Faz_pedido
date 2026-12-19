from models.variacao import Variacao


class ItemIndividual:
    def __init__(self, variacao, quantidade):
        if not isinstance(variacao, Variacao) or not variacao.disponivel_para_venda:
            raise ValueError("Escolha uma variação ativa de um produto e categoria ativos")
        if type(quantidade) is not int or quantidade <= 0:
            raise ValueError("Informe uma quantidade inteira positiva")
        self.variacao = variacao
        self.nome = f"{variacao.produto.nome} ({variacao.tamanho})"
        self.preco_unitario = variacao.preco
        self.quantidade = quantidade

    def calcular_subtotal(self):
        return self.preco_unitario * self.quantidade
