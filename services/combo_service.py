from models.combo import Combo


class ComboService:
    def __init__(self):
        self.combos = {}
        self._proximo_codigo = 1

    def cadastrar(self, nome, quantidade, preco, descricao=""):
        combo = Combo(nome, quantidade, preco, descricao)
        codigo = self._proximo_codigo
        self.combos[codigo] = combo
        self._proximo_codigo += 1
        return codigo

    def buscar(self, codigo):
        if codigo not in self.combos:
            raise ValueError("Combo não encontrado")
        return self.combos[codigo]

    def listar(self):
        return list(self.combos.items())
