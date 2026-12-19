from datetime import datetime
from itertools import count

from models.pedido import Pedido


class PedidoService:
    _sequencia = count(1)

    def __init__(self, estoque):
        self.estoque = estoque

    def enviar(self, pedido):
        if not isinstance(pedido, Pedido):
            raise ValueError("Informe um pedido válido")
        pedido._verificar_rascunho()
        combos = pedido.listar_combos()
        pacotes = pedido.listar_pacotes()
        individuais = pedido.listar_individuais()
        if not combos and not pacotes and not individuais:
            raise ValueError("O pedido precisa ter pelo menos um item")

        produtos_cadastrados = self.estoque.opcao_pacote_service.produto_service.produtos
        opcoes_cadastradas = self.estoque.opcao_pacote_service.opcoes
        unidades = {}
        pacotes_necessarios = {}
        retornos_combo = []
        retornos_pacote = []

        variacoes = {}
        retornos_individuais = []
        for item in individuais:
            codigo = self._buscar_codigo(self.estoque.variacoes.variacoes, item.variacao)
            if not item.variacao.disponivel_para_venda:
                raise ValueError("Variação, produto ou categoria desativada")
            variacoes[codigo] = variacoes.get(codigo, 0) + item.quantidade
            retornos_individuais.append((codigo, item.quantidade))

        for codigo, quantidade in variacoes.items():
            if quantidade > self.estoque.disponivel_variacao(codigo):
                raise ValueError("Estoque insuficiente para a variação")

        for item in combos:
            if not item.esta_completo():
                raise ValueError("A escolha de produtos do combo está incompleta")
            retorno_combo = {}
            for escolha in item.listar_escolhas():
                produto = escolha["produto"]
                codigo = self._buscar_codigo(produtos_cadastrados, produto)
                if not produto.disponivel_para_venda:
                    raise ValueError("O produto está desativado")
                unidades[codigo] = unidades.get(codigo, 0) + escolha["quantidade"]
                retorno_combo[codigo] = retorno_combo.get(codigo, 0) + escolha["quantidade"]
            retornos_combo.append(retorno_combo)

        for item in pacotes:
            codigo = self._buscar_codigo(opcoes_cadastradas, item.opcao)
            if not item.opcao.ativo or not item.opcao.produto.disponivel_para_venda:
                raise ValueError("O produto ou a opção de pacote está desativado")
            pacotes_necessarios[codigo] = pacotes_necessarios.get(codigo, 0) + item.quantidade
            retornos_pacote.append((codigo, item.quantidade))

        for codigo, quantidade in unidades.items():
            if quantidade > self.estoque.consultar_unidades_disponiveis(codigo):
                raise ValueError("Unidades disponíveis insuficientes para o pedido")
        for codigo, quantidade in pacotes_necessarios.items():
            if quantidade > self.estoque.consultar_pacotes_disponiveis(codigo):
                raise ValueError("Pacotes disponíveis insuficientes para o pedido")

        unidades_reservadas = []
        pacotes_reservados = []
        variacoes_reservadas = []
        try:
            for codigo, quantidade in unidades.items():
                self.estoque.reservar_unidades(codigo, quantidade)
                unidades_reservadas.append((codigo, quantidade))
            for codigo, quantidade in pacotes_necessarios.items():
                self.estoque.reservar_pacotes(codigo, quantidade)
                pacotes_reservados.append((codigo, quantidade))
            for codigo, quantidade in variacoes.items():
                self.estoque.reservar_variacao(codigo, quantidade)
                variacoes_reservadas.append((codigo, quantidade))
        except Exception:
            for codigo, quantidade in variacoes_reservadas:
                self.estoque.liberar_variacao(codigo, quantidade)
            for codigo, quantidade in unidades_reservadas:
                self.estoque.liberar_reserva_unidades(codigo, quantidade)
            for codigo, quantidade in pacotes_reservados:
                self.estoque.liberar_reserva_pacotes(codigo, quantidade)
            raise

        pedido._unidades_reservadas = unidades.copy()
        pedido._pacotes_reservados = pacotes_necessarios.copy()
        pedido._variacoes_reservadas = variacoes
        pedido._retornos_individuais = retornos_individuais
        pedido._retornos_combo = retornos_combo
        pedido._retornos_pacote = retornos_pacote
        pedido._estoque_reserva = self.estoque
        data_hora = datetime.now()
        numero = next(PedidoService._sequencia)
        pedido._data_hora = data_hora
        pedido._codigo = f"{data_hora:%Y%m}-{numero:06d}"
        pedido._situacao = "aguardando aceite"

    def _verificar_reservas(self, pedido):
        for codigo, quantidade in pedido._variacoes_reservadas.items():
            if quantidade > self.estoque.consultar_reserva_variacao(codigo):
                raise ValueError("Reserva de variação insuficiente para o pedido")
        for codigo, quantidade in pedido._unidades_reservadas.items():
            if quantidade > self.estoque.consultar_unidades_reservadas(codigo):
                raise ValueError("Reserva de unidades insuficiente para o pedido")
        for codigo, quantidade in pedido._pacotes_reservados.items():
            if quantidade > self.estoque.consultar_pacotes_reservados(codigo):
                raise ValueError("Reserva de pacotes insuficiente para o pedido")

    def aceitar(self, pedido):
        if not isinstance(pedido, Pedido):
            raise ValueError("Informe um pedido válido")
        if pedido.situacao != "aguardando aceite":
            raise ValueError("O pedido não está aguardando aceite")
        if pedido._estoque_reserva is not self.estoque:
            raise ValueError("O pedido pertence a outro estoque")

        self._verificar_reservas(pedido)
        for codigo, quantidade in pedido._unidades_reservadas.items():
            self.estoque.confirmar_saida_unidades(codigo, quantidade, pedido.codigo)
        for codigo, quantidade in pedido._pacotes_reservados.items():
            self.estoque.confirmar_saida_pacotes(codigo, quantidade, pedido.codigo)

        for codigo, quantidade in pedido._variacoes_reservadas.items():
            self.estoque.confirmar_saida_variacao(codigo, quantidade, pedido.codigo)
        pedido._situacao = "aceito"

    def cancelar(self, pedido):
        if not isinstance(pedido, Pedido):
            raise ValueError("Informe um pedido válido")
        if pedido.situacao != "aguardando aceite":
            raise ValueError("Somente pedidos aguardando aceite podem ser cancelados")
        if pedido._estoque_reserva is not self.estoque:
            raise ValueError("O pedido pertence a outro estoque")

        self._verificar_reservas(pedido)
        for codigo, quantidade in pedido._unidades_reservadas.items():
            self.estoque.liberar_reserva_unidades(codigo, quantidade)
        for codigo, quantidade in pedido._pacotes_reservados.items():
            self.estoque.liberar_reserva_pacotes(codigo, quantidade)

        for codigo, quantidade in pedido._variacoes_reservadas.items():
            self.estoque.liberar_variacao(codigo, quantidade)
        pedido._situacao = "cancelado"

    def cancelar_aceito(self, pedido, combos_retornar=(), pacotes_retornar=(), individuais_retornar=()):
        if not isinstance(pedido, Pedido):
            raise ValueError("Informe um pedido válido")
        if pedido.situacao != "aceito":
            raise ValueError("Somente pedidos aceitos podem ser cancelados dessa forma")
        if pedido._estoque_reserva is not self.estoque:
            raise ValueError("O pedido pertence a outro estoque")

        combos_retornar = self._validar_indices(combos_retornar, len(pedido._retornos_combo))
        pacotes_retornar = self._validar_indices(pacotes_retornar, len(pedido._retornos_pacote))

        individuais_retornar = self._validar_indices(individuais_retornar, len(pedido._retornos_individuais))
        for indice in individuais_retornar:
            codigo, quantidade = pedido._retornos_individuais[indice]
            self.estoque.devolver_variacao(codigo, quantidade, pedido.codigo)
        for indice in combos_retornar:
            for codigo, quantidade in pedido._retornos_combo[indice].items():
                self.estoque.devolver_unidades(codigo, quantidade, pedido.codigo)
        for indice in pacotes_retornar:
            codigo, quantidade = pedido._retornos_pacote[indice]
            self.estoque.devolver_pacotes(codigo, quantidade, pedido.codigo)

        pedido._situacao = "cancelado"

    def _validar_indices(self, indices, total):
        indices = list(indices)
        if any(type(indice) is not int or indice < 0 or indice >= total for indice in indices):
            raise ValueError("Índice de item inválido")
        if len(set(indices)) != len(indices):
            raise ValueError("O mesmo item não pode retornar duas vezes")
        return indices

    def _buscar_codigo(self, cadastro, objeto):
        for codigo, cadastrado in cadastro.items():
            if cadastrado is objeto:
                return codigo
        raise ValueError("Produto ou opção de venda não cadastrado")
