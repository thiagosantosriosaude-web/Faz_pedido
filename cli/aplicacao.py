from models.item_combo import ItemCombo
from models.item_individual import ItemIndividual
from models.item_pacote import ItemPacote
from models.pedido import Pedido
from services.categoria_service import CategoriaService
from services.combo_service import ComboService
from services.estoque_service import EstoqueService
from services.opcao_pacote_service import OpcaoPacoteService
from services.pedido_service import PedidoService
from services.produto_service import ProdutoService


def numero(mensagem):
    try:
        return int(input(mensagem).strip())
    except ValueError:
        raise ValueError("Digite um número inteiro válido.")


def dinheiro(mensagem):
    return input(mensagem).strip().replace(",", ".")


def situacao(ativo):
    return "ativo" if ativo else "inativo"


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
    def __init__(self, carregar_exemplos=True):
        self.categorias = CategoriaService()
        self.produtos = ProdutoService(self.categorias)
        self.pacotes = OpcaoPacoteService(self.produtos)
        self.combos = ComboService()
        self.estoque = EstoqueService(self.pacotes)
        self.variacoes = self.estoque.variacoes
        self.pedidos = PedidoService(self.estoque)
        self.pedidos_enviados = {}

        if carregar_exemplos:
            self.carregar_dados_iniciais()

    def carregar_dados_iniciais(self):
        cat_salgados = self.categorias.cadastrar("Salgados", "Fritos na hora ou pacotes")
        cat_bebidas = self.categorias.cadastrar("Bebidas", "Refrigerantes e sucos")

        coxinha = self.produtos.cadastrar("Coxinha de Frango", "Massa tradicional", cat_salgados, para_fritura=True)
        kibe = self.produtos.cadastrar("Kibe", "Carne temperada", cat_salgados, para_fritura=True)
        refri = self.produtos.cadastrar("Refrigerante", "Lata gelada", cat_bebidas, para_fritura=False)

        pct_coxinha = self.pacotes.cadastrar(coxinha, 25, "22.50")
        pct_kibe = self.pacotes.cadastrar(kibe, 25, "25.00")
        var_refri = self.variacoes.cadastrar(refri, "350 ml", "6.00")

        self.combos.cadastrar("Combo Festa 50", 50, "45.00", "Escolha até 50 salgados variados")

        self.estoque.entrada_pacotes(pct_coxinha, 4)
        self.estoque.entrada_pacotes(pct_kibe, 3)
        self.estoque.abrir_pacote(pct_coxinha)
        self.estoque.abrir_pacote(pct_kibe)
        self.estoque.entrada_variacao(var_refri, 20)

    # ================= CATEGORIAS =================
    def cadastrar_categoria(self):
        codigo = self.categorias.cadastrar(input("Nome: "), input("Descrição (opcional): "))
        print(f"Categoria cadastrada (Cód: {codigo}).")

    def listar_categorias(self):
        itens = self.categorias.listar()
        if not itens:
            print("Nenhuma categoria cadastrada.")
            return False
        for codigo, cat in itens:
            print(f"{codigo} - {cat.nome} [{situacao(cat.ativo)}] {cat.descricao}")
        return True

    def escolher_categoria(self):
        if not any(c.ativo for _, c in self.categorias.listar()):
            raise ValueError("Nenhuma categoria ativa. Cadastre uma primeiro.")
        self.listar_categorias()
        codigo = numero("Código da categoria: ")
        if not self.categorias.buscar(codigo).ativo:
            raise ValueError("Escolha uma categoria ativa.")
        return codigo

    def alterar_categoria(self):
        if not self.listar_categorias():
            return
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
        else:
            raise ValueError("Opção inválida.")
        print("Categoria atualizada.")

    # ================= PRODUTOS & VARIAÇÕES =================
    def listar_produtos(self):
        itens = self.produtos.listar()
        if not itens:
            print("Nenhum produto cadastrado.")
            return False
        for codigo, p in itens:
            tipo = "Fritura/Pacote" if p.para_fritura else "Individual"
            print(f"{codigo} - {p.nome} ({p.categoria.nome} | {tipo}) [{situacao(p.ativo)}]")
        return True

    def cadastrar_produto(self):
        categoria = self.escolher_categoria()
        tipo = input("1 - Pacotes e fritura | 2 - Venda individual: ").strip()
        if tipo not in ("1", "2"):
            raise ValueError("Forma de venda inválida.")
        nome = input("Nome: ")
        descricao = input("Descrição (opcional): ")
        codigo = self.produtos.cadastrar(nome, descricao, categoria, para_fritura=tipo == "1")
        print(f"Produto cadastrado (Cód: {codigo}).")

        if tipo == "2" and input("Cadastrar tamanho/preço agora? [S/n]: ").strip().lower() != "n":
            tamanho = input("Tamanho (ex.: 350 ml, unidade): ")
            cod_var = self.variacoes.cadastrar(codigo, tamanho, dinheiro("Preço: R$ "))
            print(f"Variação cadastrada (Cód: {cod_var}).")

    def alterar_produto(self):
        if not self.listar_produtos():
            return
        codigo = numero("Código do produto: ")
        produto = self.produtos.buscar(codigo)
        escolha = input("1 - Nome | 2 - Descrição | 3 - Ativar | 4 - Desativar | 5 - Categoria: ").strip()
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

    def cadastrar_variacao(self):
        if not self.listar_produtos():
            return
        codigo = numero("Código do produto individual: ")
        tamanho = input("Tamanho/apresentação: ")
        opcao = self.variacoes.cadastrar(codigo, tamanho, dinheiro("Preço: R$ "))
        print(f"Variação cadastrada (Cód: {opcao}).")

    def listar_variacoes(self, cardapio=False, categoria=None):
        exibiu = False
        for codigo, opcao in self.variacoes.listar():
            if categoria is not None and opcao.produto.categoria is not categoria:
                continue
            if cardapio and not opcao.disponivel_para_venda:
                continue
            saldo = self.estoque.disponivel_variacao(codigo)
            print(f"{codigo} - {opcao.produto.nome} ({opcao.tamanho}) | R$ {opcao.preco:.2f} | disp.: {saldo}")
            exibiu = True
        if not exibiu and not cardapio:
            print("Nenhuma variação cadastrada.")
        return exibiu

    def alterar_variacao(self):
        if not self.listar_variacoes():
            return
        opcao = self.variacoes.buscar(numero("Código da variação: "))
        escolha = input("1 - Preço | 2 - Ativar | 3 - Desativar: ").strip()
        if escolha == "1":
            opcao.preco = dinheiro("Novo preço: R$ ")
        elif escolha in ("2", "3"):
            opcao.ativo = escolha == "2"
        else:
            raise ValueError("Opção inválida.")
        print("Variação atualizada.")

    # ================= PACOTES =================
    def listar_pacotes(self, cardapio=False, categoria=None):
        exibiu = False
        for codigo, opcao in self.pacotes.listar():
            if categoria is not None and opcao.produto.categoria is not categoria:
                continue
            if cardapio and (not opcao.ativo or not opcao.produto.disponivel_para_venda):
                continue
            disp = self.estoque.consultar_pacotes_disponiveis(codigo)
            print(f"{codigo} - {opcao.produto.nome} ({opcao.quantidade} un.) | R$ {opcao.preco} | disp.: {disp}")
            exibiu = True
        if not exibiu and not cardapio:
            print("Nenhuma opção de pacote cadastrada.")
        return exibiu

    def cadastrar_pacote(self):
        if not self.listar_produtos():
            return
        codigo = numero("Código do produto: ")
        quantidade = numero("Unidades por pacote: ")
        preco = dinheiro("Preço: R$ ")
        codigo_opcao = self.pacotes.cadastrar(codigo, quantidade, preco)
        print(f"Pacote cadastrado (Cód: {codigo_opcao}).")

    def alterar_pacote(self):
        if not self.listar_pacotes():
            return
        opcao = self.pacotes.buscar(numero("Código do pacote: "))
        escolha = input("1 - Preço | 2 - Ativar | 3 - Desativar: ").strip()
        if escolha == "1":
            opcao.preco = dinheiro("Novo preço: R$ ")
        elif escolha in ("2", "3"):
            opcao.ativo = escolha == "2"
        else:
            raise ValueError("Opção inválida.")
        print("Pacote atualizado.")

    # ================= COMBOS =================
    def listar_combos(self, cardapio=False):
        exibiu = False
        total_fritura = sum(
            self.estoque.consultar_unidades_disponiveis(cod)
            for cod, prod in self.produtos.listar()
            if prod.para_fritura and prod.disponivel_para_venda
        )


        for codigo, combo in self.combos.listar():
            if cardapio and not combo.ativo:
                continue
            status_disp = "disponível" if total_fritura >= combo.quantidade else "indisponível"
            print(f"{codigo} - {combo.nome} ({combo.quantidade} un.) | R$ {combo.preco} | {status_disp}")
            exibiu = True
        if not exibiu:
            print("Nenhum combo disponível.")
        return exibiu

    def cadastrar_combo(self):
        nome = input("Nome: ")
        quantidade = numero("Quantidade de salgadinhos: ")
        preco = dinheiro("Preço: R$ ")
        descricao = input("Descrição (opcional): ")
        codigo = self.combos.cadastrar(nome, quantidade, preco, descricao)
        print(f"Combo cadastrado (Cód: {codigo}).")

    def alterar_combo(self):
        if not self.listar_combos():
            return
        combo = self.combos.buscar(numero("Código do combo: "))
        escolha = input("1 - Nome | 2 - Qtd | 3 - Preço | 4 - Ativar | 5 - Desativar: ").strip()
        if escolha == "1":
            combo.nome = input("Novo nome: ")
        elif escolha == "2":
            combo.quantidade = numero("Nova quantidade: ")
        elif escolha == "3":
            combo.preco = dinheiro("Novo preço: R$ ")
        elif escolha == "4":
            combo.ativar()
        elif escolha == "5":
            combo.desativar()
        else:
            raise ValueError("Opção inválida.")
        print("Combo atualizado.")

    # ================= ESTOQUE =================
    def consultar_estoque(self):
        print("\n--- Pacotes Fechados ---")
        for codigo, opcao in self.pacotes.listar():
            print(f"{codigo} - {opcao.produto.nome} ({opcao.quantidade} un.): "
                  f"físico {self.estoque.consultar_pacotes(codigo)} | "
                  f"res. {self.estoque.consultar_pacotes_reservados(codigo)} | "
                  f"disp. {self.estoque.consultar_pacotes_disponiveis(codigo)}")

        print("\n--- Fritura (Unidades) ---")
        for codigo, produto in self.produtos.listar():
            if produto.para_fritura:
                print(f"{codigo} - {produto.nome}: "
                      f"físico {self.estoque.consultar_unidades_fritura(codigo)} | "
                      f"res. {self.estoque.consultar_unidades_reservadas(codigo)} | "
                      f"disp. {self.estoque.consultar_unidades_disponiveis(codigo)}")

        print("\n--- Venda Individual ---")
        for codigo, opcao in self.variacoes.listar():
            print(f"{codigo} - {opcao.produto.nome} ({opcao.tamanho}): "
                  f"físico {self.estoque.consultar_variacao(codigo)} | "
                  f"res. {self.estoque.consultar_reserva_variacao(codigo)} | "
                  f"disp. {self.estoque.disponivel_variacao(codigo)}")

    def registrar_entrada(self):
        tipo = input("1 - Entrada de pacotes | 2 - Entrada individual: ").strip()
        if tipo == "1":
            if not self.listar_pacotes():
                return
            codigo = numero("Código do pacote: ")
            qtd = numero("Pacotes recebidos: ")
            print(f"Novo saldo: {self.estoque.entrada_pacotes(codigo, qtd)} pacote(s).")
        elif tipo == "2":
            if not self.listar_variacoes():
                return
            codigo = numero("Código da variação: ")
            qtd = numero("Unidades recebidas: ")
            print(f"Novo saldo: {self.estoque.entrada_variacao(codigo, qtd)} un.")
        else:
            raise ValueError("Opção inválida.")

    def abrir(self):
        if not self.listar_pacotes():
            return
        self.estoque.abrir_pacote(numero("Código do pacote a abrir: "))
        print("Pacote aberto e convertido em unidades para fritura.")

    def ajustar(self):
        tipo = input("1 - Pacotes | 2 - Fritura | 3 - Individual: ").strip()
        if tipo not in ("1", "2", "3"):
            raise ValueError("Opção inválida.")
        self.consultar_estoque()
        rotulos = {"1": "do pacote", "2": "do produto", "3": "da variação"}
        codigo = numero(f"Código {rotulos[tipo]}: ")
        quantidade = numero("Ajuste (+/-): ")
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
            return

        rotulos_tipo = {
            "entrada_pacotes": "Entrada Pacote",
            "abertura_pacote_saida": "Abertura (Pacote)",
            "abertura_pacote_entrada": "Abertura (Fritura)",
            "ajuste_pacotes": "Ajuste Pacote",
            "ajuste_unidades_fritura": "Ajuste Fritura",
            "entrada_individual": "Entrada Individual",
            "ajuste_individual": "Ajuste Individual",
            "reserva_individual": "Reserva Individual",
            "liberacao_reserva_individual": "Liberação Reserva",
            "saida_individual": "Saída Venda",
            "devolucao_individual": "Devolução Venda",
        }

        print("\n=== HISTÓRICO DE ESTOQUE ===")
        for mov in movimentacoes:
            data = mov["data_hora"].strftime("%d/%m %H:%M")
            tipo_raw = mov.get("tipo", "")
            tipo = rotulos_tipo.get(tipo_raw, tipo_raw.replace("_", " ").capitalize())

            # Descobre o nome do item mesmo nos registros que só guardam código
            item = mov.get("item")
            if not item:
                if "codigo_opcao" in mov:
                    opcao = self.pacotes.buscar(mov["codigo_opcao"])
                    item = f"Pacote #{mov['codigo_opcao']} - {opcao.produto.nome} ({opcao.quantidade} un.)"
                elif "codigo_produto" in mov:
                    prod = self.produtos.buscar(mov["codigo_produto"])
                    item = f"Fritura #{mov['codigo_produto']} - {prod.nome}"
                else:
                    item = "Item não especificado"

            qtd = mov.get("quantidade", 0)
            sinal = "+" if qtd > 0 else ""
            saldo = mov.get("saldo_novo", "-")

            extras = []
            if mov.get("codigo_pedido"):
                extras.append(f"Pedido: {mov['codigo_pedido']}")
            if mov.get("motivo"):
                extras.append(f"Motivo: {mov['motivo']}")
            sufixo = f" | {' | '.join(extras)}" if extras else ""

            print(f"[{data}] {tipo:<18} | {item:<34} | {sinal}{qtd:>3} (Saldo: {saldo}){sufixo}")



    # ================= PEDIDOS =================
    def cardapio(self):
        print("\n=== CARDÁPIO ===")
        print("\n[Combos]")
        self.listar_combos(cardapio=True)
        for codigo, categoria in self.categorias.listar():
            if not categoria.ativo:
                continue
            produtos = self.produtos.listar_por_categoria(codigo)
            if not any(p.ativo for _, p in produtos):
                continue
            print(f"\n[{categoria.nome}]")
            for cod_p, prod in produtos:
                if prod.ativo and prod.para_fritura:
                    disp = self.estoque.consultar_unidades_disponiveis(cod_p)
                    print(f"  * {prod.nome} (para combo) | disp.: {disp} un.")
            self.listar_pacotes(cardapio=True, categoria=categoria)
            self.listar_variacoes(cardapio=True, categoria=categoria)

    def novo_pedido(self):
        pedido = Pedido(input("Observação (opcional): "))
        while True:
            print("\n[Pedido] 1-Combo | 2-Pacote | 3-Individual | 4-Resumo | 5-Enviar | 0-Cancelar")
            escolha = input("Escolha: ").strip()
            try:
                if escolha == "0":
                    print("Rascunho descartado.")
                    return
                if escolha == "1":
                    if not self.listar_combos(cardapio=True):
                        continue
                    combo = self.combos.buscar(numero("Código do combo: "))
                    item = ItemCombo(combo)
                    while not item.esta_completo():
                        print(f"\nFaltam {item.quantidade_combo - item.total_escolhido()} un.:")
                        self.cardapio_produtos(pedido=pedido, item_atual=item)
                        cod_salgado = numero("Código do salgado: ")
                        produto = self.produtos.buscar(cod_salgado)
                        qtd = numero("Quantidade: ")

                        disp_real = self._saldo_disponivel_rascunho(cod_salgado, pedido, item)
                        if qtd > disp_real:
                            raise ValueError(f"Saldo insuficiente no rascunho (disponível: {disp_real} un.).")

                        item.adicionar_produto(produto, qtd)
                    pedido.adicionar_combo(item)
                    print("Combo adicionado.")
                elif escolha == "2":
                    if not self.listar_pacotes(cardapio=True):
                        continue
                    opcao = self.pacotes.buscar(numero("Código do pacote: "))
                    pedido.adicionar_pacote(ItemPacote(opcao, numero("Qtd de pacotes: ")))
                    print("Pacote adicionado.")
                elif escolha == "3":
                    if not self.listar_variacoes(cardapio=True):
                        continue
                    opcao = self.variacoes.buscar(numero("Código do item: "))
                    pedido.adicionar_individual(ItemIndividual(opcao, numero("Quantidade: ")))
                    print("Item adicionado.")
                elif escolha == "4":
                    self.mostrar_pedido(pedido)
                elif escolha == "5":
                    self.pedidos.enviar(pedido)
                    self.pedidos_enviados[pedido.codigo] = pedido
                    print(f"Pedido {pedido.codigo} enviado! Total: R$ {pedido.calcular_total()}")
                    return
                else:
                    print("Opção inválida.")
            except ValueError as erro:
                print(f"Erro: {erro}")



    def _saldo_disponivel_rascunho(self, codigo_produto, pedido=None, item_atual=None):
        disp = self.estoque.consultar_unidades_disponiveis(codigo_produto)
        
        # Desconta salgados já colocados em outros combos dentro deste mesmo pedido
        if pedido:
            for combo_item in pedido.listar_combos():
                for escolha in combo_item.listar_escolhas():
                    if escolha.get("codigo") == codigo_produto or escolha.get("nome") == self.produtos.buscar(codigo_produto).nome:
                        disp -= escolha["quantidade"]
                        
        # Desconta salgados já escolhidos no combo que está sendo montado agora
        if item_atual:
            for escolha in item_atual.listar_escolhas():
                if escolha.get("codigo") == codigo_produto or escolha.get("nome") == self.produtos.buscar(codigo_produto).nome:
                    disp -= escolha["quantidade"]
                    
        return max(0, disp)

    def cardapio_produtos(self, pedido=None, item_atual=None):
        for codigo, produto in self.produtos.listar():
            if produto.para_fritura and produto.disponivel_para_venda:
                disp = self._saldo_disponivel_rascunho(codigo, pedido, item_atual)
                print(f"  {codigo} - {produto.nome} (disp.: {disp})")


    def mostrar_pedido(self, pedido):
        print(f"\nPedido: {pedido.codigo or 'Rascunho'} | Status: {pedido.situacao}")
        for i, item in enumerate(pedido.listar_combos(), 1):
            escolhas = ", ".join(f"{e['quantidade']}x {e['nome']}" for e in item.listar_escolhas())
            print(f"  Combo {i}: {item.nome_combo} ({escolhas}) - R$ {item.preco_combo}")
        for i, item in enumerate(pedido.listar_pacotes(), 1):
            print(f"  Pacote {i}: {item.quantidade}x {item.nome_produto} ({item.unidades_por_pacote} un.) - R$ {item.calcular_subtotal()}")
        for i, item in enumerate(pedido.listar_individuais(), 1):
            print(f"  Item {i}: {item.quantidade}x {item.nome} - R$ {item.calcular_subtotal():.2f}")
        print(f"Obs.: {pedido.observacao or '-'} | TOTAL: R$ {pedido.calcular_total()}")

    def listar_pedidos(self):
        if not self.pedidos_enviados:
            print("Nenhum pedido enviado.")
            return
        for pedido in self.pedidos_enviados.values():
            self.mostrar_pedido(pedido)

    def buscar_pedido(self, situacoes):
        disponiveis = [p for p in self.pedidos_enviados.values() if p.situacao in situacoes]
        if not disponiveis:
            raise ValueError("Nenhum pedido disponível para essa ação.")
        for pedido in disponiveis:
            self.mostrar_pedido(pedido)
        codigo = input("Código ou número final do pedido: ").strip()
        encontrados = [p for p in disponiveis if p.codigo == codigo]
        if not encontrados and codigo.isdigit():
            encontrados = [p for p in disponiveis if int(p.codigo.rsplit("-", 1)[1]) == int(codigo)]
        if not encontrados:
            raise ValueError("Pedido não encontrado.")
        if len(encontrados) > 1:
            raise ValueError("Mais de um pedido encontrado. Informe o código completo.")
        return encontrados[0]

    def aceitar_pedido(self):
        aguardando = [p for p in self.pedidos_enviados.values() if p.situacao == "aguardando aceite"]
        if not aguardando:
            print("Nenhum pedido aguardando aceite.")
            return
        for i, p in enumerate(aguardando, 1):
            print(f"{i} - {p.codigo} | Total: R$ {p.calcular_total()}")
        escolha = numero("Número da lista (0 para voltar): ")
        if escolha == 0:
            return
        if not (1 <= escolha <= len(aguardando)):
            raise ValueError("Número inválido.")
        pedido = aguardando[escolha - 1]
        self.mostrar_pedido(pedido)
        if input("Confirmar aceite? [s/N]: ").strip().lower() == "s":
            self.pedidos.aceitar(pedido)
            print("Pedido aceito.")

    def cancelar_pedido(self):
        pedido = self.buscar_pedido(("aguardando aceite", "aceito"))
        self.mostrar_pedido(pedido)
        if pedido.situacao == "aguardando aceite":
            self.pedidos.cancelar(pedido)
        else:
            combos = [i for i, item in enumerate(pedido.listar_combos())
                      if input(f"Devolver combo {item.nome_combo}? [s/N]: ").strip().lower() == "s"]
            pacotes = [i for i, item in enumerate(pedido.listar_pacotes())
                       if input(f"Devolver pacote {item.nome_produto}? [s/N]: ").strip().lower() == "s"]
            individuais = [i for i, item in enumerate(pedido.listar_individuais())
                           if input(f"Devolver {item.nome}? [s/N]: ").strip().lower() == "s"]
            self.pedidos.cancelar_aceito(pedido, combos, pacotes, individuais)
        print("Pedido cancelado.")

    # ================= NAVEGAÇÃO =================
    def menu_cadastros(self):
        executar_menu("Cadastros", {
            "1": ("Produtos (Cadastrar/Listar/Alterar)", lambda: executar_menu("Produtos", {
                "1": ("Cadastrar produto", self.cadastrar_produto),
                "2": ("Listar produtos", self.listar_produtos),
                "3": ("Alterar produto", self.alterar_produto),
                "4": ("Nova variação individual", self.cadastrar_variacao),
                "5": ("Alterar variação individual", self.alterar_variacao),
            })),
            "2": ("Pacotes (Cadastrar/Listar/Alterar)", lambda: executar_menu("Pacotes", {
                "1": ("Cadastrar pacote", self.cadastrar_pacote),
                "2": ("Listar pacotes", self.listar_pacotes),
                "3": ("Alterar pacote", self.alterar_pacote),
            })),
            "3": ("Combos (Cadastrar/Listar/Alterar)", lambda: executar_menu("Combos", {
                "1": ("Cadastrar combo", self.cadastrar_combo),
                "2": ("Listar combos", self.listar_combos),
                "3": ("Alterar combo", self.alterar_combo),
            })),
            "4": ("Categorias", lambda: executar_menu("Categorias", {
                "1": ("Cadastrar categoria", self.cadastrar_categoria),
                "2": ("Listar categorias", self.listar_categorias),
                "3": ("Alterar categoria", self.alterar_categoria),
            })),
        })

    def menu_estoque(self):
        executar_menu("Estoque", {
            "1": ("Consultar saldos", self.consultar_estoque),
            "2": ("Registrar entrada", self.registrar_entrada),
            "3": ("Abrir pacote para fritura", self.abrir),
            "4": ("Ajuste manual", self.ajustar),
            "5": ("Histórico de movimentações", self.historico),
        })

    def menu_pedidos(self):
        executar_menu("Pedidos", {
            "1": ("Novo pedido", self.novo_pedido),
            "2": ("Ver cardápio", self.cardapio),
            "3": ("Listar pedidos", self.listar_pedidos),
            "4": ("Aceitar pedido", self.aceitar_pedido),
            "5": ("Cancelar pedido", self.cancelar_pedido),
        })

    def iniciar(self):
        print("FAZ PEDIDO (Dados de teste carregados)")
        executar_menu("Menu Principal", {
            "1": ("Pedidos", self.menu_pedidos),
            "2": ("Estoque", self.menu_estoque),
            "3": ("Cadastros", self.menu_cadastros),
        })
        print("Até logo!")


if __name__ == "__main__":
    try:
        Aplicacao(carregar_exemplos=True).iniciar()
    except (EOFError, KeyboardInterrupt):
        print("\nPrograma encerrado.")
