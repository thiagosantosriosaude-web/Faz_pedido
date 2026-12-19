from datetime import datetime

from services.variacao_service import VariacaoService


class EstoqueService:
    def __init__(self, opcao_pacote_service):
        self.opcao_pacote_service = opcao_pacote_service
        self._pacotes_fechados = {}
        self._pacotes_reservados = {}
        self._unidades_fritura = {}
        self._unidades_fritura_reservadas = {}
        self._historico = []
        self.variacoes = VariacaoService(opcao_pacote_service.produto_service)
        self._saldos = {}
        self._reservas = {}

    def consultar_pacotes(self, codigo_opcao):
        self.opcao_pacote_service.buscar(codigo_opcao)
        return self._pacotes_fechados.get(codigo_opcao, 0)

    def consultar_pacotes_reservados(self, codigo_opcao):
        self.opcao_pacote_service.buscar(codigo_opcao)
        return self._pacotes_reservados.get(codigo_opcao, 0)

    def consultar_pacotes_disponiveis(self, codigo_opcao):
        return (self.consultar_pacotes(codigo_opcao)
                - self.consultar_pacotes_reservados(codigo_opcao))

    def reservar_pacotes(self, codigo_opcao, quantidade):
        if type(quantidade) is not int or quantidade <= 0:
            raise ValueError("A quantidade deve ser um número inteiro maior que zero")
        if quantidade > self.consultar_pacotes_disponiveis(codigo_opcao):
            raise ValueError("Pacotes disponíveis insuficientes para reserva")
        reservados = self.consultar_pacotes_reservados(codigo_opcao)
        self._pacotes_reservados[codigo_opcao] = reservados + quantidade

    def liberar_reserva_pacotes(self, codigo_opcao, quantidade):
        if type(quantidade) is not int or quantidade <= 0:
            raise ValueError("A quantidade deve ser um número inteiro maior que zero")
        reservados = self.consultar_pacotes_reservados(codigo_opcao)
        if quantidade > reservados:
            raise ValueError("Quantidade superior aos pacotes reservados")
        self._pacotes_reservados[codigo_opcao] = reservados - quantidade

    def confirmar_saida_pacotes(self, codigo_opcao, quantidade, codigo_pedido=None):
        if type(quantidade) is not int or quantidade <= 0:
            raise ValueError("A quantidade deve ser um número inteiro maior que zero")
        reservados = self.consultar_pacotes_reservados(codigo_opcao)
        if quantidade > reservados:
            raise ValueError("Quantidade superior aos pacotes reservados")
        saldo = self.consultar_pacotes(codigo_opcao)
        self._pacotes_reservados[codigo_opcao] = reservados - quantidade
        self._pacotes_fechados[codigo_opcao] = saldo - quantidade
        self._historico.append({
            "data_hora": datetime.now(),
            "tipo": "saida_pacotes_reservados",
            "codigo_pedido": codigo_pedido,
            "codigo_opcao": codigo_opcao,
            "quantidade_pacotes": quantidade,
        })

    def entrada_pacotes(self, codigo_opcao, quantidade):
        if type(quantidade) is not int or quantidade <= 0:
            raise ValueError("A quantidade deve ser um número inteiro maior que zero")

        saldo_atual = self.consultar_pacotes(codigo_opcao)
        self._pacotes_fechados[codigo_opcao] = saldo_atual + quantidade
        self._historico.append({
            "data_hora": datetime.now(),
            "tipo": "entrada_pacotes",
            "codigo_opcao": codigo_opcao,
            "quantidade_pacotes": quantidade,
        })
        return self._pacotes_fechados[codigo_opcao]

    def consultar_unidades_fritura(self, codigo_produto):
        produto = self.opcao_pacote_service.produto_service.buscar(codigo_produto)
        return self._unidades_fritura.get(produto, 0)

    def consultar_unidades_reservadas(self, codigo_produto):
        produto = self.opcao_pacote_service.produto_service.buscar(codigo_produto)
        return self._unidades_fritura_reservadas.get(produto, 0)

    def consultar_unidades_disponiveis(self, codigo_produto):
        return (self.consultar_unidades_fritura(codigo_produto)
                - self.consultar_unidades_reservadas(codigo_produto))

    def reservar_unidades(self, codigo_produto, quantidade):
        if type(quantidade) is not int or quantidade <= 0:
            raise ValueError("A quantidade deve ser um número inteiro maior que zero")
        if quantidade > self.consultar_unidades_disponiveis(codigo_produto):
            raise ValueError("Unidades disponíveis insuficientes para reserva")
        produto = self.opcao_pacote_service.produto_service.buscar(codigo_produto)
        reservadas = self.consultar_unidades_reservadas(codigo_produto)
        self._unidades_fritura_reservadas[produto] = reservadas + quantidade

    def liberar_reserva_unidades(self, codigo_produto, quantidade):
        if type(quantidade) is not int or quantidade <= 0:
            raise ValueError("A quantidade deve ser um número inteiro maior que zero")
        reservadas = self.consultar_unidades_reservadas(codigo_produto)
        if quantidade > reservadas:
            raise ValueError("Quantidade superior às unidades reservadas")
        produto = self.opcao_pacote_service.produto_service.buscar(codigo_produto)
        self._unidades_fritura_reservadas[produto] = reservadas - quantidade

    def confirmar_saida_unidades(self, codigo_produto, quantidade, codigo_pedido=None):
        if type(quantidade) is not int or quantidade <= 0:
            raise ValueError("A quantidade deve ser um número inteiro maior que zero")
        reservadas = self.consultar_unidades_reservadas(codigo_produto)
        if quantidade > reservadas:
            raise ValueError("Quantidade superior às unidades reservadas")
        produto = self.opcao_pacote_service.produto_service.buscar(codigo_produto)
        saldo = self.consultar_unidades_fritura(codigo_produto)
        self._unidades_fritura_reservadas[produto] = reservadas - quantidade
        self._unidades_fritura[produto] = saldo - quantidade
        self._historico.append({
            "data_hora": datetime.now(),
            "tipo": "saida_unidades_reservadas",
            "codigo_pedido": codigo_pedido,
            "codigo_produto": codigo_produto,
            "produto": produto.nome,
            "quantidade_unidades": quantidade,
        })

    def abrir_pacote(self, codigo_opcao):
        opcao = self.opcao_pacote_service.buscar(codigo_opcao)
        saldo_pacotes = self.consultar_pacotes(codigo_opcao)
        if self.consultar_pacotes_disponiveis(codigo_opcao) < 1:
            raise ValueError("Não há pacote fechado disponível para abertura")

        saldo_unidades = self._unidades_fritura.get(opcao.produto, 0)
        self._pacotes_fechados[codigo_opcao] = saldo_pacotes - 1
        self._unidades_fritura[opcao.produto] = saldo_unidades + opcao.quantidade
        self._historico.append({
            "data_hora": datetime.now(),
            "tipo": "abertura_pacote",
            "codigo_opcao": codigo_opcao,
            "produto": opcao.produto.nome,
            "quantidade_pacotes": 1,
            "quantidade_unidades": opcao.quantidade,
        })

    def _validar_ajuste(self, quantidade, motivo):
        if type(quantidade) is not int or quantidade == 0:
            raise ValueError("O ajuste deve ser um número inteiro diferente de zero")
        if not isinstance(motivo, str) or not motivo.strip():
            raise ValueError("O motivo do ajuste é obrigatório")

    def ajustar_pacotes(self, codigo_opcao, quantidade, motivo):
        self._validar_ajuste(quantidade, motivo)
        saldo_atual = self.consultar_pacotes(codigo_opcao)
        novo_saldo = saldo_atual + quantidade
        if novo_saldo < 0:
            raise ValueError("O ajuste não pode deixar o estoque negativo")
        if novo_saldo < self.consultar_pacotes_reservados(codigo_opcao):
            raise ValueError("O ajuste não pode reduzir o estoque abaixo dos pacotes reservados")

        self._pacotes_fechados[codigo_opcao] = novo_saldo
        self._historico.append({
            "data_hora": datetime.now(),
            "tipo": "ajuste_pacotes",
            "codigo_opcao": codigo_opcao,
            "quantidade_pacotes": quantidade,
            "motivo": motivo.strip(),
        })
        return novo_saldo

    def ajustar_unidades_fritura(self, codigo_produto, quantidade, motivo):
        self._validar_ajuste(quantidade, motivo)
        produto = self.opcao_pacote_service.produto_service.buscar(codigo_produto)
        if not produto.para_fritura:
            raise ValueError("Ajuste o estoque da variação individual")
        saldo_atual = self.consultar_unidades_fritura(codigo_produto)
        novo_saldo = saldo_atual + quantidade
        if novo_saldo < 0:
            raise ValueError("O ajuste não pode deixar o estoque negativo")
        if novo_saldo < self.consultar_unidades_reservadas(codigo_produto):
            raise ValueError("O ajuste não pode reduzir o estoque abaixo das unidades reservadas")

        self._unidades_fritura[produto] = novo_saldo
        self._historico.append({
            "data_hora": datetime.now(),
            "tipo": "ajuste_unidades_fritura",
            "codigo_produto": codigo_produto,
            "produto": produto.nome,
            "quantidade_unidades": quantidade,
            "motivo": motivo.strip(),
        })
        return novo_saldo

    def listar_historico(self):
        return [movimentacao.copy() for movimentacao in self._historico]

    def devolver_pacotes(self, codigo_opcao, quantidade, codigo_pedido=None):
        if type(quantidade) is not int or quantidade <= 0:
            raise ValueError("A quantidade deve ser um número inteiro maior que zero")
        saldo = self.consultar_pacotes(codigo_opcao)
        self._pacotes_fechados[codigo_opcao] = saldo + quantidade
        self._historico.append({
            "data_hora": datetime.now(),
            "tipo": "devolucao_pacotes",
            "codigo_pedido": codigo_pedido,
            "codigo_opcao": codigo_opcao,
            "quantidade_pacotes": quantidade,
        })

    def devolver_unidades(self, codigo_produto, quantidade, codigo_pedido=None):
        if type(quantidade) is not int or quantidade <= 0:
            raise ValueError("A quantidade deve ser um número inteiro maior que zero")
        produto = self.opcao_pacote_service.produto_service.buscar(codigo_produto)
        saldo = self.consultar_unidades_fritura(codigo_produto)
        self._unidades_fritura[produto] = saldo + quantidade
        self._historico.append({
            "data_hora": datetime.now(),
            "tipo": "devolucao_unidades",
            "codigo_pedido": codigo_pedido,
            "codigo_produto": codigo_produto,
            "produto": produto.nome,
            "quantidade_unidades": quantidade,
        })

    def consultar_variacao(self, codigo):
        self.variacoes.buscar(codigo)
        return self._saldos.get(codigo, 0)

    def consultar_reserva_variacao(self, codigo):
        self.variacoes.buscar(codigo)
        return self._reservas.get(codigo, 0)

    def disponivel_variacao(self, codigo):
        return self.consultar_variacao(codigo) - self.consultar_reserva_variacao(codigo)

    def _validar_quantidade(self, quantidade):
        if type(quantidade) is not int or quantidade <= 0:
            raise ValueError("Informe uma quantidade inteira positiva")

    def _movimentar_variacao(self, codigo, quantidade, tipo, pedido=None, motivo=""):
        saldo = self.consultar_variacao(codigo) + quantidade
        if saldo < self.consultar_reserva_variacao(codigo):
            raise ValueError("O saldo não pode ficar abaixo da quantidade reservada")
        self._saldos[codigo] = saldo
        self._historico.append({
            "data_hora": datetime.now(),
            "tipo": tipo,
            "codigo_variacao": codigo,
            "quantidade": quantidade,
            "codigo_pedido": pedido,
            "motivo": motivo,
        })
        return saldo

    def entrada_variacao(self, codigo, quantidade):
        self._validar_quantidade(quantidade)
        return self._movimentar_variacao(codigo, quantidade, "entrada_individual")

    def ajustar_variacao(self, codigo, quantidade, motivo):
        self._validar_ajuste(quantidade, motivo)
        return self._movimentar_variacao(codigo, quantidade, "ajuste_individual", motivo=motivo.strip())

    def reservar_variacao(self, codigo, quantidade):
        self._validar_quantidade(quantidade)
        if quantidade > self.disponivel_variacao(codigo):
            raise ValueError("Estoque insuficiente para a variação")
        self._reservas[codigo] = self.consultar_reserva_variacao(codigo) + quantidade

    def liberar_variacao(self, codigo, quantidade):
        self._validar_quantidade(quantidade)
        reservado = self.consultar_reserva_variacao(codigo)
        if quantidade > reservado:
            raise ValueError("Reserva insuficiente para a variação")
        self._reservas[codigo] = reservado - quantidade

    def confirmar_saida_variacao(self, codigo, quantidade, pedido):
        self.liberar_variacao(codigo, quantidade)
        self._movimentar_variacao(codigo, -quantidade, "saida_individual", pedido)

    def devolver_variacao(self, codigo, quantidade, pedido):
        self._validar_quantidade(quantidade)
        self._movimentar_variacao(codigo, quantidade, "devolucao_individual", pedido)
