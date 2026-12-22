"""Script opcional e idempotente para popular o MySQL atual com o cardápio completo do PedeTasty.

Adiciona categorias, salgados (fritos e assados), bebidas, opções de pacote,
estoque de pacotes, unidades para fritura e combos — sem apagar nem duplicar
itens ou pedidos que já existam no banco.

Uso:
    python -m api.popular_cardapio_completo
    python -m api.popular_cardapio_completo --repor-zerados
"""

import argparse
import sys

import mysql.connector

from api.setup_banco import preparar_estrutura_banco
from repositorios import ErroBanco, conectar

CATEGORIAS_PADRAO = [
    ("Fritos", "Salgados fritos crocantes, perfeitos em pacotes ou combos."),
    ("Assados", "Salgados assados de massa leve e recheio generoso."),
    ("Bebidas", "Refrigerantes gelados em pack para acompanhar o pedido."),
]

# (nome, descricao, categoria_nome, para_fritura, unidades_por_pacote, preco, qtd_pacotes, qtd_unidades_fritura)
PRODUTOS_PADRAO = [
    (
        "Coxinha de Frango",
        "Massa macia com frango desfiado e temperado.",
        "Fritos",
        1,
        25,
        "22.50",
        6,
        60,
    ),
    (
        "Kibe",
        "Trigo e carne bovina temperada com hortelã.",
        "Fritos",
        1,
        25,
        "25.00",
        4,
        45,
    ),
    (
        "Bolinha de Queijo",
        "Queijo derretido por dentro, crocante por fora.",
        "Fritos",
        1,
        25,
        "21.00",
        5,
        50,
    ),
    (
        "Pastel de Carne",
        "Massa fina e sequinha com carne moída refogada.",
        "Fritos",
        1,
        20,
        "26.00",
        0,
        30,
    ),
    (
        "Esfiha de Carne",
        "Esfiha aberta com carne temperada e tomate.",
        "Assados",
        0,
        20,
        "28.00",
        5,
        0,
    ),
    (
        "Enroladinho de Salsicha",
        "Massa fofa assada com salsicha e gergelim.",
        "Assados",
        0,
        20,
        "24.00",
        2,
        0,
    ),
    (
        "Empada de Frango",
        "Massa amanteigada e recheio cremoso de frango.",
        "Assados",
        0,
        15,
        "29.00",
        4,
        0,
    ),
    (
        "Folhado de Queijo e Presunto",
        "Massa folhada dourada com queijo e presunto.",
        "Assados",
        0,
        15,
        "32.00",
        1,
        0,
    ),
    (
        "Refrigerante",
        "Pack gelado com latas de 350 ml (cola e guaraná).",
        "Bebidas",
        0,
        6,
        "28.00",
        5,
        0,
    ),
]

# (nome, quantidade_unidades, preco, descricao)
COMBOS_PADRAO = [
    (
        "Combo Festa 100",
        100,
        "85.00",
        "Monte seu cento escolhendo até 100 salgados para fritura.",
    ),
    (
        "Combo Festa 50",
        50,
        "45.00",
        "Escolha 50 salgados variados entre os sabores para fritura.",
    ),
    (
        "Combo 25 Variados",
        25,
        "24.00",
        "Ideal para dividir no lanche — escolha 25 salgados fritos.",
    ),
    (
        "Combo 12 Lanche",
        12,
        "13.50",
        "Porção na medida certa com 12 salgados à sua escolha.",
    ),
]


def popular_cardapio_completo(repor_zerados: bool = False) -> dict[str, int]:
    """Garante todos os itens do cardápio PedeTasty sem apagar dados existentes."""
    resumo = {
        "categorias_criadas": 0,
        "produtos_criados": 0,
        "opcoes_criadas": 0,
        "combos_criados": 0,
        "estoques_repostos": 0,
    }

    with conectar() as conexao:
        conexao.start_transaction()
        try:
            with conexao.cursor(dictionary=True) as cursor:
                # 1. Categorias
                cat_ids: dict[str, int] = {}
                for nome, descricao in CATEGORIAS_PADRAO:
                    cursor.execute("SELECT id FROM categorias WHERE nome = %s", (nome,))
                    existente = cursor.fetchone()
                    if existente:
                        cat_ids[nome] = int(existente["id"])
                    else:
                        cursor.execute(
                            "INSERT INTO categorias (nome, descricao, ativo) VALUES (%s, %s, 1)",
                            (nome, descricao),
                        )
                        cat_ids[nome] = int(cursor.lastrowid)
                        resumo["categorias_criadas"] += 1

                # 2. Produtos, opções de pacote e estoques
                for (
                    nome,
                    descricao,
                    categoria_nome,
                    para_fritura,
                    unidades_por_pacote,
                    preco,
                    qtd_pacotes,
                    qtd_unidades,
                ) in PRODUTOS_PADRAO:
                    cursor.execute("SELECT id FROM produtos WHERE nome = %s", (nome,))
                    prod_row = cursor.fetchone()
                    if prod_row:
                        produto_id = int(prod_row["id"])
                    else:
                        cursor.execute(
                            """
                            INSERT INTO produtos (nome, descricao, ativo, categoria_id, para_fritura)
                            VALUES (%s, %s, 1, %s, %s)
                            """,
                            (nome, descricao, cat_ids[categoria_nome], para_fritura),
                        )
                        produto_id = int(cursor.lastrowid)
                        resumo["produtos_criados"] += 1

                    # Verifica se o produto já possui opção de pacote com essa quantidade
                    cursor.execute(
                        """
                        SELECT id FROM opcoes_pacote
                        WHERE produto_id = %s AND unidades_por_pacote = %s
                        """,
                        (produto_id, unidades_por_pacote),
                    )
                    op_row = cursor.fetchone()
                    if op_row:
                        opcao_id = int(op_row["id"])
                    else:
                        cursor.execute(
                            """
                            INSERT INTO opcoes_pacote (produto_id, unidades_por_pacote, preco, ativo)
                            VALUES (%s, %s, %s, 1)
                            """,
                            (produto_id, unidades_por_pacote, preco),
                        )
                        opcao_id = int(cursor.lastrowid)
                        resumo["opcoes_criadas"] += 1

                    # Estoque de pacotes
                    cursor.execute(
                        "SELECT quantidade FROM estoque_pacotes WHERE opcao_pacote_id = %s",
                        (opcao_id,),
                    )
                    est_row = cursor.fetchone()
                    if est_row is None:
                        cursor.execute(
                            "INSERT INTO estoque_pacotes (opcao_pacote_id, quantidade) VALUES (%s, %s)",
                            (opcao_id, qtd_pacotes),
                        )
                    elif repor_zerados and int(est_row["quantidade"]) == 0 and qtd_pacotes > 0:
                        cursor.execute(
                            "UPDATE estoque_pacotes SET quantidade = %s WHERE opcao_pacote_id = %s",
                            (qtd_pacotes, opcao_id),
                        )
                        resumo["estoques_repostos"] += 1

                    # Estoque de unidades para fritura (apenas produtos para_fritura)
                    if para_fritura:
                        cursor.execute(
                            "SELECT quantidade FROM estoque_unidades WHERE produto_id = %s",
                            (produto_id,),
                        )
                        un_row = cursor.fetchone()
                        if un_row is None:
                            cursor.execute(
                                "INSERT INTO estoque_unidades (produto_id, quantidade) VALUES (%s, %s)",
                                (produto_id, qtd_unidades),
                            )
                        elif repor_zerados and int(un_row["quantidade"]) == 0 and qtd_unidades > 0:
                            cursor.execute(
                                "UPDATE estoque_unidades SET quantidade = %s WHERE produto_id = %s",
                                (qtd_unidades, produto_id),
                            )
                            resumo["estoques_repostos"] += 1

                # 3. Combos
                for nome, quantidade, preco, descricao in COMBOS_PADRAO:
                    cursor.execute("SELECT id FROM combos WHERE nome = %s", (nome,))
                    if cursor.fetchone():
                        continue
                    cursor.execute(
                        """
                        INSERT INTO combos (nome, quantidade, preco, descricao, ativo)
                        VALUES (%s, %s, %s, %s, 1)
                        """,
                        (nome, quantidade, preco, descricao),
                    )
                    resumo["combos_criados"] += 1

            conexao.commit()
        except Exception:
            conexao.rollback()
            raise

    return resumo


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Popula o MySQL com o cardápio completo do PedeTasty (idempotente)."
    )
    parser.add_argument(
        "--repor-zerados",
        action="store_true",
        help="Também repõe estoques que estejam em 0 para os valores padrão do cardápio.",
    )
    args = parser.parse_args(argv)

    try:
        preparar_estrutura_banco()
        resumo = popular_cardapio_completo(repor_zerados=args.repor_zerados)
    except ErroBanco as erro:
        print(f"[ERRO] {erro}", file=sys.stderr)
        return 1
    except mysql.connector.Error as erro:
        print(f"[ERRO] Falha no MySQL ({erro.errno}).", file=sys.stderr)
        return 1

    print("[OK] Cardápio completo PedeTasty sincronizado no MySQL!")
    print(f"  Categorias criadas: {resumo['categorias_criadas']}")
    print(f"  Produtos criados:   {resumo['produtos_criados']}")
    print(f"  Pacotes criados:    {resumo['opcoes_criadas']}")
    print(f"  Combos criados:     {resumo['combos_criados']}")
    if resumo["estoques_repostos"]:
        print(f"  Estoques repostos:  {resumo['estoques_repostos']}")
    print("Recarregue http://127.0.0.1:8000/app para ver todos os itens e fotos.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
