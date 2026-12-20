"""Inicialização automática do banco MySQL do Faz Pedido.

Cria o banco (se não existir), aplica as tabelas de docs/estrutura-banco.sql
com IF NOT EXISTS e, opcionalmente, popula dados iniciais quando o cardápio
estiver vazio.

Uso:
    python -m api.setup_banco
    python -m api.setup_banco --com-exemplos
    python -m api.setup_banco --sem-exemplos
"""

import argparse
import os
import re
import sys
from pathlib import Path

import mysql.connector
from dotenv import dotenv_values

from repositorios import ErroBanco, RepositorioMySQL, conectar

RAIZ_PROJETO = Path(__file__).resolve().parents[1]
ARQUIVO_ENV = RAIZ_PROJETO / ".env"
ARQUIVO_SQL = RAIZ_PROJETO / "docs" / "estrutura-banco.sql"

_PADRAO_NOME_BANCO = re.compile(r"^[A-Za-z0-9_]+$")


def ler_configuracao_banco() -> dict[str, str | int]:
    """Lê e valida as variáveis de conexão do .env ou ambiente."""
    arquivo = dotenv_values(ARQUIVO_ENV, interpolate=False)
    nomes = ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME")
    config = {nome: os.environ.get(nome, arquivo.get(nome) or "") for nome in nomes}

    faltando = [nome for nome, valor in config.items() if not valor.strip()]
    if faltando:
        raise ErroBanco("Preencha no .env as variáveis " + ", ".join(faltando))

    try:
        porta = int(config["DB_PORT"])
        if not 1 <= porta <= 65535:
            raise ValueError
    except ValueError:
        raise ErroBanco("DB_PORT deve ser um número inteiro de 1 a 65535.") from None

    nome_banco = config["DB_NAME"].strip()
    if not _PADRAO_NOME_BANCO.match(nome_banco):
        raise ErroBanco("DB_NAME deve conter apenas letras, números e underline (_).")

    return {
        "host": config["DB_HOST"].strip(),
        "port": porta,
        "user": config["DB_USER"].strip(),
        "password": config["DB_PASSWORD"],
        "database": nome_banco,
    }


def extrair_comandos_tabelas(conteudo_sql: str) -> list[str]:
    """Extrai comandos CREATE TABLE de docs/estrutura-banco.sql ignorando comentários."""
    linhas_limpas = [
        linha
        for linha in conteudo_sql.splitlines()
        if not linha.lstrip().startswith("--")
    ]
    texto = "\n".join(linhas_limpas)
    comandos = []
    for trecho in texto.split(";"):
        sql = trecho.strip()
        if not sql:
            continue
        inicio = sql.upper()
        if inicio.startswith(("CREATE DATABASE", "USE ")):
            continue
        comandos.append(sql)
    return comandos


def preparar_estrutura_banco(arquivo_sql: Path = ARQUIVO_SQL) -> dict[str, object]:
    """Garante que o banco e todas as tabelas de docs/estrutura-banco.sql existam."""
    config = ler_configuracao_banco()
    if not arquivo_sql.exists():
        raise ErroBanco(f"Arquivo SQL não encontrado: {arquivo_sql}")

    comandos = extrair_comandos_tabelas(arquivo_sql.read_text(encoding="utf-8"))
    nome_banco = str(config["database"])

    try:
        conexao = mysql.connector.connect(
            host=config["host"],
            port=config["port"],
            user=config["user"],
            password=config["password"],
            charset="utf8mb4",
            connection_timeout=5,
        )
    except mysql.connector.Error as erro:
        orientacoes = {
            1045: "Confira DB_USER, DB_PASSWORD e as permissões do usuário.",
            2003: "Confira se o MySQL está em execução e verifique DB_HOST e DB_PORT.",
        }
        detalhe = orientacoes.get(
            erro.errno, "Confira o servidor MySQL e as configurações do .env."
        )
        raise ErroBanco(f"Falha na conexão MySQL ({erro.errno}). {detalhe}") from None

    with conexao as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{nome_banco}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
            )
            cursor.execute(f"USE `{nome_banco}`")
            for comando in comandos:
                cursor.execute(comando)
        conn.commit()

    return dict(RepositorioMySQL().verificar_estrutura())


def banco_esta_vazio() -> bool:
    """Retorna True se ainda não houver nenhuma categoria cadastrada."""
    with conectar() as conexao:
        conexao.start_transaction(readonly=True)
        with conexao.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM categorias")
            total = cursor.fetchone()[0]
    return int(total) == 0


def popular_dados_iniciais() -> bool:
    """Insere dados iniciais de exemplo apenas se o banco estiver vazio."""
    if not banco_esta_vazio():
        return False

    with conectar() as conexao:
        conexao.start_transaction()
        try:
            with conexao.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO categorias (nome, descricao, ativo) VALUES (%s, %s, 1)",
                    ("Salgados", "Fritos na hora ou pacotes"),
                )
                cat_salgados = int(cursor.lastrowid)

                cursor.execute(
                    "INSERT INTO categorias (nome, descricao, ativo) VALUES (%s, %s, 1)",
                    ("Bebidas", "Refrigerantes e sucos"),
                )
                cat_bebidas = int(cursor.lastrowid)

                cursor.execute(
                    """
                    INSERT INTO produtos (nome, descricao, ativo, categoria_id, para_fritura)
                    VALUES (%s, %s, 1, %s, 1)
                    """,
                    ("Coxinha de Frango", "Massa tradicional", cat_salgados),
                )
                prod_coxinha = int(cursor.lastrowid)

                cursor.execute(
                    """
                    INSERT INTO produtos (nome, descricao, ativo, categoria_id, para_fritura)
                    VALUES (%s, %s, 1, %s, 1)
                    """,
                    ("Kibe", "Carne temperada", cat_salgados),
                )
                prod_kibe = int(cursor.lastrowid)

                cursor.execute(
                    """
                    INSERT INTO produtos (nome, descricao, ativo, categoria_id, para_fritura)
                    VALUES (%s, %s, 1, %s, 0)
                    """,
                    ("Refrigerante", "Lata gelada", cat_bebidas),
                )

                cursor.execute(
                    """
                    INSERT INTO opcoes_pacote (produto_id, unidades_por_pacote, preco, ativo)
                    VALUES (%s, %s, %s, 1)
                    """,
                    (prod_coxinha, 25, "22.50"),
                )
                op_coxinha = int(cursor.lastrowid)

                cursor.execute(
                    """
                    INSERT INTO opcoes_pacote (produto_id, unidades_por_pacote, preco, ativo)
                    VALUES (%s, %s, %s, 1)
                    """,
                    (prod_kibe, 25, "25.00"),
                )
                op_kibe = int(cursor.lastrowid)

                cursor.execute(
                    "INSERT INTO estoque_pacotes (opcao_pacote_id, quantidade) VALUES (%s, %s)",
                    (op_coxinha, 4),
                )
                cursor.execute(
                    "INSERT INTO estoque_pacotes (opcao_pacote_id, quantidade) VALUES (%s, %s)",
                    (op_kibe, 3),
                )

                cursor.execute(
                    "INSERT INTO estoque_unidades (produto_id, quantidade) VALUES (%s, %s)",
                    (prod_coxinha, 25),
                )
                cursor.execute(
                    "INSERT INTO estoque_unidades (produto_id, quantidade) VALUES (%s, %s)",
                    (prod_kibe, 25),
                )

                cursor.execute(
                    """
                    INSERT INTO combos (nome, quantidade, preco, descricao, ativo)
                    VALUES (%s, %s, %s, %s, 1)
                    """,
                    ("Combo Festa 50", 50, "45.00", "Escolha até 50 salgados variados"),
                )
            conexao.commit()
        except Exception:
            conexao.rollback()
            raise
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Prepara o banco de dados MySQL do Faz Pedido."
    )
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument(
        "--com-exemplos",
        action="store_true",
        help="Insere cardápio inicial de exemplo automaticamente se o banco estiver vazio.",
    )
    grupo.add_argument(
        "--sem-exemplos",
        action="store_true",
        help="Não pergunta nem insere dados iniciais de exemplo.",
    )
    args = parser.parse_args(argv)

    try:
        resultado = preparar_estrutura_banco()
    except ErroBanco as erro:
        print(f"[ERRO] {erro}", file=sys.stderr)
        return 1
    except mysql.connector.Error as erro:
        print(f"[ERRO] Falha no MySQL ({erro.errno}).", file=sys.stderr)
        return 1

    print(
        f"[OK] Banco '{resultado['banco']}' pronto com "
        f"{len(resultado['tabelas'])} tabela(s)."
    )
    pendencias = resultado.get("pendencias") or []
    if pendencias:
        print("[AVISO] Pendências na estrutura:")
        for item in pendencias:
            print(f"  - {item}")
        return 1

    if args.sem_exemplos:
        return 0

    if banco_esta_vazio():
        inserir = args.com_exemplos
        if not inserir:
            resposta = input(
                "O banco está vazio. Deseja cadastrar um cardápio inicial de exemplo? [S/n]: "
            ).strip().lower()
            inserir = resposta in ("", "s", "sim", "y", "yes")
        if inserir:
            popular_dados_iniciais()
            print("[OK] Cardápio inicial de exemplo inserido com sucesso.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
