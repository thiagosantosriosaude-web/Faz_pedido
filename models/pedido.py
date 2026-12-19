from decimal import Decimal

from models.item_combo import ItemCombo
from models.item_individual import ItemIndividual
from models.item_pacote import ItemPacote


class Pedido:
    def __init__(self, observacao=""):
        if not isinstance(observacao, str):
            raise ValueError("A observação deve ser um texto")
        self.observacao = observacao.strip()
        self._individuais = []
        self._variacoes_reservadas = {}
        self._retornos_individuais = []
        self._itens_combo = []
        self._itens_pacote = []
        self._situacao = "rascunho"
        self._codigo = None
        self._data_hora = None
        self._unidades_reservadas = {}
        self._pacotes_reservados = {}
        self._estoque_reserva = None
        self._retornos_combo = []
        self._retornos_pacote = []

    @property
    def situacao(self):
        return self._situacao

    @property
    def codigo(self):
        return self._codigo

    @property
    def data_hora(self):
        return self._data_hora

    def _verificar_rascunho(self):
        if self.situacao != "rascunho":
            raise ValueError("O pedido já foi enviado")

    def adicionar_combo(self, item):
        self._verificar_rascunho()
        if not isinstance(item, ItemCombo):
            raise ValueError("Informe um item de combo válido")
        if not item.esta_completo():
            raise ValueError("A escolha de produtos do combo está incompleta")
        self._itens_combo.append(item)

    def listar_combos(self):
        return list(self._itens_combo)

    def adicionar_pacote(self, item):
        self._verificar_rascunho()
        if not isinstance(item, ItemPacote):
            raise ValueError("Informe um item de pacote válido")
        self._itens_pacote.append(item)

    def listar_pacotes(self):
        return list(self._itens_pacote)

    def adicionar_individual(self, item):
        self._verificar_rascunho()
        if not isinstance(item, ItemIndividual):
            raise ValueError("Informe um item individual válido")
        self._individuais.append(item)

    def listar_individuais(self):
        return list(self._individuais)

    def calcular_total(self):
        total_combos = sum((item.preco_combo for item in self._itens_combo), Decimal("0.00"))
        total_pacotes = sum((item.calcular_subtotal() for item in self._itens_pacote), Decimal("0.00"))
        total_individuais = sum(item.calcular_subtotal() for item in self._individuais)
        return total_combos + total_pacotes + total_individuais
