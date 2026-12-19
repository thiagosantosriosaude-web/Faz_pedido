"""Conexão com o MySQL do Faz Pedido. Teste com python -m repositorios.banco."""

import os
from pathlib import Path

import mysql.connector
from dotenv import dotenv_values


ARQUIVO_ENV = Path(__file__).resolve().parents[1] / ".env"


class ErroBanco(Exception):
    """Falha de configuração ou de conexão, sem mostrar as credenciais."""


def conectar():
    """Abre uma conexão. Use 'with conectar() as conexao' para fechá-la ao sair."""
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

    try:
        return mysql.connector.connect(
            host=config["DB_HOST"],
            port=porta,
            user=config["DB_USER"],
            password=config["DB_PASSWORD"],
            database=config["DB_NAME"],
            charset="utf8mb4",
            connection_timeout=5,
        )
    except mysql.connector.Error as erro:
        orientacoes = {
            1045: "Confira DB_USER, DB_PASSWORD e as permissões do usuário.",
            1049: "Confira DB_NAME e se o banco existe no MySQL.",
            2003: "Confira se o MySQL está em execução e verifique DB_HOST e DB_PORT.",
        }
        detalhe = orientacoes.get(erro.errno, "Confira o servidor e as configurações do .env.")
        raise ErroBanco(f"Falha na conexão MySQL ({erro.errno}). {detalhe}") from None


if __name__ == "__main__":
    try:
        with conectar() as conexao:
            print(f"Conexão com o MySQL confirmada. Banco selecionado: {conexao.database}")
    except ErroBanco as erro:
        raise SystemExit(str(erro))
