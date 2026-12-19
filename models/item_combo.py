from models.combo import Combo
from models.produto import Produto


class ItemCombo:
    def __init__(self, combo):
        if not isinstance(combo, Combo):
            raise ValueError("Informe um combo válido")
        if not combo.ativo:
            raise ValueError("O combo está desativado")

        self.nome_combo = combo.nome
        self.quantidade_combo = combo.quantidade
        self.preco_combo = combo.preco
        self._escolhas = []

    def adicionar_produto(self, produto, quantidade):
        if not isinstance(produto, Produto):
            raise ValueError("Informe um produto válido")
        if not produto.para_fritura:
            raise ValueError("Somente produtos para fritura podem compor o combo")
        if not produto.disponivel_para_venda:
            raise ValueError("O produto está desativado")
        if type(quantidade) is not int or quantidade <= 0:
            raise ValueError("A quantidade deve ser um número inteiro maior que zero")
        if self.total_escolhido() + quantidade > self.quantidade_combo:
            raise ValueError("A quantidade ultrapassa o total do combo")

        self._escolhas.append({
            "produto": produto,
            "nome": produto.nome,
            "quantidade": quantidade,
        })

    def total_escolhido(self):
        return sum(escolha["quantidade"] for escolha in self._escolhas)

    def esta_completo(self):
        return self.total_escolhido() == self.quantidade_combo

    def listar_escolhas(self):
        return [escolha.copy() for escolha in self._escolhas]
