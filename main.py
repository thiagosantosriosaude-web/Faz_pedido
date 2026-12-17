from categoria_service import CategoriaService
from item_individual import ItemIndividual
from combo_service import ComboService
from estoque_service import EstoqueService
from item_combo import ItemCombo
from item_pacote import ItemPacote
from opcao_pacote_service import OpcaoPacoteService
from pedido import Pedido
from pedido_service import PedidoService
from produto_service import ProdutoService


def numero(mensagem):
    try:
        return int(input(mensagem).strip())
    except ValueError:
        raise ValueError("Digite um número inteiro válido.")


def dinheiro(mensagem):
    return input(mensagem).strip().replace(",", ".")


def situacao(ativo):
    return "ativo" if ativo else "desativado"


def executar_menu(titulo, opcoes):
    while True:
        print(f"\n=== {titulo} ===")
        for codigo, (descricao, _) in opcoes.items():
            print(f"{codigo} - {descricao}")
        print("0 - Voltar")
        escolha = input("Escolha: ").strip()
        if escolha == "0":
            return
        if escolha not in opcoes:
            print("Opção inválida.")
            continue
        try:
            opcoes[escolha][1]()
        except ValueError as erro:
            print(f"Não foi possível concluir: {erro}")


class Aplicacao:
    def __init__(self):
        self.categorias = CategoriaService()
        self.produtos = ProdutoService(self.categorias)
        self.pacotes = OpcaoPacoteService(self.produtos)
        self.combos = ComboService()
        self.estoque = EstoqueService(self.pacotes)
        self.variacoes = self.estoque.variacoes
        self.pedidos = PedidoService(self.estoque)
        self.pedidos_enviados = {}

    def cadastrar_categoria(self):
        codigo = self.categorias.cadastrar(input("Nome: "), input("Descrição (opcional): "))
        print(f"Categoria cadastrada. Código: {codigo}")

    def listar_categorias(self):
        if not self.categorias.listar():
            print("Nenhuma categoria cadastrada.")
        for codigo, categoria in self.categorias.listar():
            print(f"{codigo} - {categoria.nome} | {situacao(categoria.ativo)} | {categoria.descricao}")

    def escolher_categoria(self):
        if not any(c.ativo for _, c in self.categorias.listar()):
            raise ValueError("Cadastre ou ative uma categoria na opção 10 de Cadastros.")
        self.listar_categorias()
        codigo = numero("Código da categoria: ")
        if not self.categorias.buscar(codigo).ativo:
            raise ValueError("Escolha uma categoria ativa")
        return codigo

    def alterar_categoria(self):
        self.listar_categorias()
        codigo = numero("Código da categoria: ")
        categoria = self.categorias.buscar(codigo)
        escolha = input("1 - Nome | 2 - Descrição | 3 - Ativar | 4 - Desativar: ").strip()
        if escolha == "1":
            self.categorias.alterar_nome(codigo, input("Novo nome: "))
        elif escolha == "2":
            categoria.descricao = input("Descrição: ")
        elif escolha == "3":
            categoria.ativar()
        elif escolha == "4":
            categoria.desativar()
            print("Os produtos dessa categoria saíram do cardápio.")
        else:
            raise ValueError("Opção inválida.")
        print("Categoria atualizada.")

    def menu_categorias(self):
        executar_menu("Categorias", {
            "1": ("Cadastrar categoria", self.cadastrar_categoria),
            "2": ("Listar categorias", self.listar_categorias),
            "3": ("Alterar ou ativar/desativar categoria", self.alterar_categoria),
        })

    def cadastrar_variacao(self):
        self.listar_produtos()
        codigo = numero("Código do produto de venda individual: ")
        tamanho = input("Tamanho ou apresentação (ex.: 350 ml, unidade): ")
        opcao = self.variacoes.cadastrar(codigo, tamanho, dinheiro("Preço: R$ "))
        print(f"Variação cadastrada. Código: {opcao}")

    def listar_variacoes(self, cardapio=False, categoria=None):
        if not self.variacoes.listar() and not cardapio:
            print("Nenhuma variação cadastrada.")
        for codigo, opcao in self.variacoes.listar():
            if categoria is not None and opcao.produto.categoria is not categoria:
                continue
            if cardapio and not opcao.disponivel_para_venda:
                continue
            saldo = self.estoque.disponivel_variacao(codigo)
            print(f"{codigo} - {opcao.produto.nome} ({opcao.tamanho}) | R$ {opcao.preco:.2f} | "
                  f"disponível: {saldo or 'indisponível'} | {situacao(opcao.ativo)}")

    def alterar_variacao(self):
        self.listar_variacoes()
        opcao = self.variacoes.buscar(numero("Código da variação: "))
        escolha = input("1 - Preço | 2 - Ativar | 3 - Desativar: ").strip()
        if escolha == "1":
            opcao.preco = dinheiro("Novo preço: R$ ")
        elif escolha in ("2", "3"):
            opcao.ativo = escolha == "2"
        else:
            raise ValueError("Opção inválida.")
        print("Variação atualizada.")

    def menu_variacoes(self):
        executar_menu("Variações de venda individual", {
            "1": ("Cadastrar variação", self.cadastrar_variacao),
            "2": ("Listar variações", self.listar_variacoes),
            "3": ("Alterar preço ou ativar/desativar", self.alterar_variacao),
        })

    def listar_produtos(self):
        itens = self.produtos.listar()
        if not itens:
            print("Nenhum produto cadastrado.")
        for codigo, produto in itens:
            tipo = "pacotes e fritura" if produto.para_fritura else "venda individual"
            print(f"{codigo} - {produto.nome} | {produto.categoria.nome} | {tipo} | "
                  f"{situacao(produto.ativo)} | {produto.descricao}")

    def cadastrar_produto(self):
        categoria = self.escolher_categoria()
        tipo = input("1 - Pacotes e fritura | 2 - Venda individual: ").strip()
        if tipo not in ("1", "2"):
            raise ValueError("Forma de venda inválida")
        nome = input("Nome: ")
        descricao = input("Descrição (opcional): ")
        codigo = self.produtos.cadastrar(nome, descricao, categoria, para_fritura=tipo == "1")
        print(f"Produto cadastrado. Código: {codigo}")

    def alterar_produto(self):
        self.listar_produtos()
        codigo = numero("Código do produto: ")
        produto = self.produtos.buscar(codigo)
        print("1 - Alterar nome | 2 - Alterar descrição | 3 - Ativar | 4 - Desativar | 5 - Categoria")
        escolha = input("Escolha: ").strip()
        if escolha == "1":
            self.produtos.alterar_nome(codigo, input("Novo nome: "))
        elif escolha == "2":
            produto.descricao = input("Nova descrição: ")
        elif escolha == "3":
            produto.ativar()
        elif escolha == "4":
            produto.desativar()
        elif escolha == "5":
            produto.categoria = self.categorias.buscar(self.escolher_categoria())
        else:
            raise ValueError("Opção inválida.")
        print("Produto atualizado.")

    def listar_pacotes(self, cardapio=False, categoria=None):
        itens = self.pacotes.listar()
        if not itens and not cardapio:
            print("Nenhuma opção de pacote cadastrada.")
        for codigo, opcao in itens:
            if categoria is not None and opcao.produto.categoria is not categoria:
                continue
            if cardapio and (not opcao.ativo or not opcao.produto.disponivel_para_venda):
                continue
            disponiveis = self.estoque.consultar_pacotes_disponiveis(codigo)
            disponibilidade = str(disponiveis) if disponiveis else "indisponível"
            print(f"{codigo} - {opcao.produto.nome} | {opcao.quantidade} un./pacote | "
                  f"R$ {opcao.preco} | disponível: {disponibilidade} | {situacao(opcao.ativo)}")

    def cadastrar_pacote(self):
        self.listar_produtos()
        codigo = numero("Código do produto: ")
        quantidade = numero("Unidades por pacote: ")
        preco = dinheiro("Preço (ex.: 12,00): R$ ")
        codigo_opcao = self.pacotes.cadastrar(codigo, quantidade, preco)
        print(f"Opção de pacote cadastrada. Código: {codigo_opcao}")

    def alterar_pacote(self):
        self.listar_pacotes()
        opcao = self.pacotes.buscar(numero("Código da opção: "))
        print("1 - Alterar preço | 2 - Ativar | 3 - Desativar")
        escolha = input("Escolha: ").strip()
        if escolha == "1":
            opcao.preco = dinheiro("Novo preço: R$ ")
        elif escolha == "2":
            opcao.ativar()
        elif escolha == "3":
            opcao.desativar()
        else:
            raise ValueError("Opção inválida.")
        print("Opção atualizada.")

    def listar_combos(self, cardapio=False):
        itens = self.combos.listar()
        if not itens:
            print("Nenhum combo cadastrado.")
        for codigo, combo in itens:
            if cardapio and not combo.ativo:
                continue
            total_disponivel = sum(
                self.estoque.consultar_unidades_disponiveis(codigo_produto)
                for codigo_produto, produto in self.produtos.listar() if produto.para_fritura and produto.disponivel_para_venda
            )
            disponibilidade = "disponível" if total_disponivel >= combo.quantidade else "indisponível"
            print(f"{codigo} - {combo.nome} | {combo.quantidade} unidades | "
                  f"R$ {combo.preco} | {situacao(combo.ativo)} | {disponibilidade} | {combo.descricao}")

    def cadastrar_combo(self):
        nome = input("Nome: ")
        quantidade = numero("Quantidade de salgadinhos: ")
        preco = dinheiro("Preço: R$ ")
        descricao = input("Descrição (opcional): ")
        codigo = self.combos.cadastrar(nome, quantidade, preco, descricao)
        print(f"Combo cadastrado. Código: {codigo}")

    def alterar_combo(self):
        self.listar_combos()
        combo = self.combos.buscar(numero("Código do combo: "))
        print("1 - Nome | 2 - Quantidade | 3 - Preço | 4 - Descrição | 5 - Ativar | 6 - Desativar")
        escolha = input("Escolha: ").strip()
        if escolha == "1":
            combo.nome = input("Novo nome: ")
        elif escolha == "2":
            combo.quantidade = numero("Nova quantidade: ")
        elif escolha == "3":
            combo.preco = dinheiro("Novo preço: R$ ")
        elif escolha == "4":
            combo.descricao = input("Nova descrição: ")
        elif escolha == "5":
            combo.ativar()
        elif escolha == "6":
            combo.desativar()
        else:
            raise ValueError("Opção inválida.")
        print("Combo atualizado.")

    def consultar_estoque(self):
        print("\nPacotes físicos:")
        for codigo, opcao in self.pacotes.listar():
            print(f"{codigo} - {opcao.produto.nome} ({opcao.quantidade} un.): "
                  f"físico {self.estoque.consultar_pacotes(codigo)}, "
                  f"reservado {self.estoque.consultar_pacotes_reservados(codigo)}, "
                  f"disponível {self.estoque.consultar_pacotes_disponiveis(codigo)}")
        print("\nUnidades para fritura:")
        for codigo, produto in self.produtos.listar():
            if not produto.para_fritura:
                continue
            print(f"{codigo} - {produto.nome}: físico {self.estoque.consultar_unidades_fritura(codigo)}, "
                  f"reservado {self.estoque.consultar_unidades_reservadas(codigo)}, "
                  f"disponível {self.estoque.consultar_unidades_disponiveis(codigo)}")

        print("\nVenda individual:")
        for codigo, opcao in self.variacoes.listar():
            print(f"{codigo} - {opcao.produto.nome} ({opcao.tamanho}): "
                  f"físico {self.estoque.consultar_variacao(codigo)}, "
                  f"reservado {self.estoque.consultar_reserva_variacao(codigo)}, "
                  f"disponível {self.estoque.disponivel_variacao(codigo)}")

    def entrada_individual(self):
        self.listar_variacoes()
        codigo = numero("Código da variação: ")
        saldo = self.estoque.entrada_variacao(codigo, numero("Unidades recebidas: "))
        print(f"Novo saldo: {saldo}")

    def entrada(self):
        self.listar_pacotes()
        codigo = numero("Código da opção de pacote: ")
        quantidade = numero("Quantidade de pacotes recebidos: ")
        print(f"Novo saldo: {self.estoque.entrada_pacotes(codigo, quantidade)}")

    def abrir(self):
        self.listar_pacotes()
        self.estoque.abrir_pacote(numero("Código da opção a abrir: "))
        print("Pacote aberto; unidades adicionadas ao estoque para fritura.")

    def ajustar(self):
        print("1 - Pacotes | 2 - Unidades para fritura | 3 - Venda individual")
        tipo = input("Escolha: ").strip()
        if tipo not in ("1", "2", "3"):
            raise ValueError("Opção inválida.")
        self.consultar_estoque()
        rotulos = {"1": "da opção de pacote", "2": "do produto", "3": "da variação"}
        codigo = numero(f"Código {rotulos[tipo]}: ")
        quantidade = numero("Ajuste (positivo para entrada, negativo para saída): ")
        motivo = input("Motivo: ")
        if tipo == "1":
            saldo = self.estoque.ajustar_pacotes(codigo, quantidade, motivo)
        elif tipo == "3":
            saldo = self.estoque.ajustar_variacao(codigo, quantidade, motivo)
        else:
            saldo = self.estoque.ajustar_unidades_fritura(codigo, quantidade, motivo)
        print(f"Novo saldo físico: {saldo}")

    def historico(self):
        movimentacoes = self.estoque.listar_historico()
        if not movimentacoes:
            print("Nenhuma movimentação registrada.")
        for mov in movimentacoes:
            data = mov["data_hora"].strftime("%d/%m/%Y %H:%M:%S")
            detalhes = ", ".join(f"{chave}: {valor}" for chave, valor in mov.items() if chave != "data_hora")
            print(f"{data} | {detalhes}")

    def cardapio(self):
        print("\nCombos:")
        self.listar_combos(cardapio=True)
        for codigo, categoria in self.categorias.listar():
            if not categoria.ativo:
                continue
            produtos = self.produtos.listar_por_categoria(codigo)
            if not any(produto.ativo for _, produto in produtos):
                continue
            print(f"\n=== {categoria.nome} ===")
            for codigo_produto, produto in produtos:
                if produto.ativo and produto.para_fritura:
                    saldo = self.estoque.consultar_unidades_disponiveis(codigo_produto)
                    print(f"Para combos: {produto.nome} | disponível: {saldo or 'indisponível'}")
            self.listar_pacotes(cardapio=True, categoria=categoria)
            self.listar_variacoes(cardapio=True, categoria=categoria)

    def novo_pedido(self):
        pedido = Pedido(input("Observação do pedido (opcional): "))
        while True:
            print("\n1 - Adicionar combo | 2 - Adicionar pacote | 3 - Ver pedido | 4 - Enviar | 5 - Adicionar individual | 0 - Desistir")
            escolha = input("Escolha: ").strip()
            try:
                if escolha == "0":
                    print("Rascunho descartado; nenhuma reserva foi feita.")
                    return
                if escolha == "1":
                    self.listar_combos(cardapio=True)
                    combo = self.combos.buscar(numero("Código do combo: "))
                    item = ItemCombo(combo)
                    while not item.esta_completo():
                        print(f"Faltam {item.quantidade_combo - item.total_escolhido()} unidades.")
                        self.cardapio_produtos()
                        produto = self.produtos.buscar(numero("Código do produto: "))
                        item.adicionar_produto(produto, numero("Quantidade: "))
                    pedido.adicionar_combo(item)
                    print("Combo adicionado.")
                elif escolha == "2":
                    self.listar_pacotes(cardapio=True)
                    opcao = self.pacotes.buscar(numero("Código da opção de pacote: "))
                    pedido.adicionar_pacote(ItemPacote(opcao, numero("Quantidade de pacotes: ")))
                    print("Pacote adicionado.")
                elif escolha == "5":
                    self.listar_variacoes(cardapio=True)
                    opcao = self.variacoes.buscar(numero("Código da variação: "))
                    pedido.adicionar_individual(ItemIndividual(opcao, numero("Quantidade: ")))
                    print("Item individual adicionado.")
                elif escolha == "3":
                    self.mostrar_pedido(pedido)
                elif escolha == "4":
                    self.pedidos.enviar(pedido)
                    self.pedidos_enviados[pedido.codigo] = pedido
                    print(f"Pedido enviado: {pedido.codigo} | Total: R$ {pedido.calcular_total()}")
                    return
                else:
                    print("Opção inválida.")
            except ValueError as erro:
                print(f"Não foi possível concluir: {erro}")

    def cardapio_produtos(self):
        for codigo, produto in self.produtos.listar():
            if produto.para_fritura and produto.disponivel_para_venda:
                disponivel = self.estoque.consultar_unidades_disponiveis(codigo)
                print(f"{codigo} - {produto.nome} | disponível: {disponivel}")

    def mostrar_pedido(self, pedido):
        print(f"\nPedido: {pedido.codigo or 'rascunho'} | {pedido.situacao}")
        if pedido.data_hora:
            print(f"Data: {pedido.data_hora.strftime('%d/%m/%Y %H:%M:%S')}")
        for indice, item in enumerate(pedido.listar_combos(), 1):
            print(f"Combo {indice}: {item.nome_combo} | R$ {item.preco_combo}")
            for escolha in item.listar_escolhas():
                print(f"  {escolha['nome']}: {escolha['quantidade']} unidade(s)")
        for indice, item in enumerate(pedido.listar_pacotes(), 1):
            print(f"Pacote {indice}: {item.nome_produto}, {item.unidades_por_pacote} un. | "
                  f"{item.quantidade} pacote(s) | R$ {item.calcular_subtotal()}")
        for indice, item in enumerate(pedido.listar_individuais(), 1):
            print(f"Individual {indice}: {item.quantidade} x {item.nome} | R$ {item.calcular_subtotal():.2f}")
        print(f"Observação: {pedido.observacao or '-'} | Total: R$ {pedido.calcular_total()}")

    def listar_pedidos(self):
        if not self.pedidos_enviados:
            print("Nenhum pedido enviado.")
        for pedido in self.pedidos_enviados.values():
            self.mostrar_pedido(pedido)

    def buscar_pedido(self, situacoes):
        disponiveis = [
            pedido for pedido in self.pedidos_enviados.values()
            if pedido.situacao in situacoes
        ]
        if not disponiveis:
            raise ValueError("Não há pedidos disponíveis para esta operação.")

        print("\nPedidos disponíveis:")
        for pedido in disponiveis:
            self.mostrar_pedido(pedido)

        codigo = input("Código completo ou número final do pedido: ").strip()
        encontrados = [pedido for pedido in disponiveis if pedido.codigo == codigo]
        if not encontrados and codigo.isascii() and codigo.isdigit():
            numero_informado = int(codigo)
            encontrados = [
                pedido for pedido in disponiveis
                if int(pedido.codigo.rsplit("-", 1)[1]) == numero_informado
            ]
        if not encontrados:
            raise ValueError("Pedido não encontrado entre os pedidos listados.")
        if len(encontrados) > 1:
            raise ValueError("Há mais de um pedido com esse número. Informe o código completo.")
        return encontrados[0]

    def aceitar_pedido(self):
        aguardando = [
            pedido for pedido in self.pedidos_enviados.values()
            if pedido.situacao == "aguardando aceite"
        ]
        if not aguardando:
            print("Não há pedidos aguardando aceite.")
            return

        print("\nPedidos aguardando aceite:")
        for indice, pedido in enumerate(aguardando, 1):
            print(f"{indice} - Pedido {pedido.codigo} | Total: R$ {pedido.calcular_total()}")
        escolha = numero("Escolha o número da lista ou 0 para voltar: ")
        if escolha == 0:
            return
        if escolha < 1 or escolha > len(aguardando):
            raise ValueError("Número da lista inválido.")

        pedido = aguardando[escolha - 1]
        self.mostrar_pedido(pedido)
        resposta = input("Aceitar este pedido? [s/N]: ").strip().lower()
        if resposta != "s":
            print("Pedido não aceito; a reserva continua ativa.")
            return
        self.pedidos.aceitar(pedido)
        print("Pedido aceito. O pagamento é tratado fora do sistema.")

    def cancelar_pedido(self):
        pedido = self.buscar_pedido(("aguardando aceite", "aceito"))
        self.mostrar_pedido(pedido)
        if pedido.situacao == "aguardando aceite":
            self.pedidos.cancelar(pedido)
        elif pedido.situacao == "aceito":
            combos = []
            pacotes = []
            print("Informe quais itens completos podem voltar ao estoque.")
            for indice, item in enumerate(pedido.listar_combos()):
                resposta = input(f"Devolver combo {indice + 1} ({item.nome_combo})? [s/N]: ").strip().lower()
                if resposta == "s":
                    combos.append(indice)
            for indice, item in enumerate(pedido.listar_pacotes()):
                resposta = input(f"Devolver pacote {indice + 1} ({item.nome_produto}, {item.quantidade} pacote(s))? [s/N]: ").strip().lower()
                if resposta == "s":
                    pacotes.append(indice)
            individuais = []
            for indice, item in enumerate(pedido.listar_individuais()):
                resposta = input(f"Devolver {item.quantidade} x {item.nome}? [s/N]: ")
                if resposta.strip().lower() == "s":
                    individuais.append(indice)
            self.pedidos.cancelar_aceito(pedido, combos, pacotes, individuais)
        else:
            raise ValueError("Este pedido não pode ser cancelado.")
        print("Pedido cancelado.")

    def menu_cadastros(self):
        executar_menu("Cadastros", {
            "1": ("Cadastrar produto", self.cadastrar_produto),
            "2": ("Listar produtos", self.listar_produtos),
            "3": ("Alterar ou ativar/desativar produto", self.alterar_produto),
            "4": ("Cadastrar opção de pacote", self.cadastrar_pacote),
            "5": ("Listar opções de pacote", self.listar_pacotes),
            "6": ("Alterar ou ativar/desativar pacote", self.alterar_pacote),
            "7": ("Cadastrar combo", self.cadastrar_combo),
            "8": ("Listar combos", self.listar_combos),
            "9": ("Alterar ou ativar/desativar combo", self.alterar_combo),
            "10": ("Categorias", self.menu_categorias),
            "11": ("Variações de venda individual", self.menu_variacoes),
        })

    def menu_estoque(self):
        executar_menu("Estoque", {
            "1": ("Consultar saldos", self.consultar_estoque),
            "2": ("Registrar entrada de pacotes", self.entrada),
            "3": ("Abrir pacote", self.abrir),
            "4": ("Ajustar estoque", self.ajustar),
            "5": ("Consultar histórico", self.historico),
            "6": ("Registrar entrada de venda individual", self.entrada_individual),
        })

    def menu_pedidos(self):
        executar_menu("Pedidos", {
            "1": ("Ver cardápio", self.cardapio),
            "2": ("Criar e enviar pedido", self.novo_pedido),
            "3": ("Listar pedidos", self.listar_pedidos),
            "4": ("Aceitar pedido", self.aceitar_pedido),
            "5": ("Cancelar pedido", self.cancelar_pedido),
        })

    def iniciar(self):
        print("FAZ PEDIDO")
        print("Os dados ficam em memória até você fechar o programa.")
        executar_menu("Menu principal", {
            "1": ("Cadastros", self.menu_cadastros),
            "2": ("Estoque", self.menu_estoque),
            "3": ("Pedidos e cardápio", self.menu_pedidos),
        })
        print("Até logo!")


if __name__ == "__main__":
    try:
        Aplicacao().iniciar()
    except (EOFError, KeyboardInterrupt):
        print("\nPrograma encerrado.")
