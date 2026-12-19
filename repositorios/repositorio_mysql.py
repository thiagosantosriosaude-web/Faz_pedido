"""Conferência do passo 7. Execute com python -m repositorios.repositorio_mysql."""

from typing import TypedDict, TypeGuard

import mysql.connector

if __package__:
    from .banco import ErroBanco, conectar
else:  # Execução direta do arquivo pelo VS Code.
    from banco import ErroBanco, conectar


# Estrutura mínima do pedido de pacotes, conforme as páginas 16 a 18 do guia.
COLUNAS_ESPERADAS = {
    "categorias": {"id", "nome", "descricao", "ativo"},
    "produtos": {"id", "categoria_id", "nome", "descricao", "para_fritura", "ativo"},
    "opcoes_pacote": {"id", "produto_id", "unidades_por_pacote", "preco", "ativo"},
    "estoque_pacotes": {"opcao_pacote_id", "quantidade"},
    "pedidos": {"id", "data_hora", "situacao", "valor_total", "observacao"},
    "itens_pacote_pedido": {
        "id", "pedido_id", "opcao_pacote_id", "nome_produto", "unidades_por_pacote",
        "quantidade_pacotes", "preco_unitario",
    },
    "reservas_pacotes": {"id", "item_pacote_id", "quantidade", "situacao"},
}

Vinculo = tuple[str, str, str, str]

VINCULOS_ESPERADOS: set[Vinculo] = {
    ("produtos", "categoria_id", "categorias", "id"),
    ("opcoes_pacote", "produto_id", "produtos", "id"),
    ("estoque_pacotes", "opcao_pacote_id", "opcoes_pacote", "id"),
    ("itens_pacote_pedido", "pedido_id", "pedidos", "id"),
    ("itens_pacote_pedido", "opcao_pacote_id", "opcoes_pacote", "id"),
    ("reservas_pacotes", "item_pacote_id", "itens_pacote_pedido", "id"),
}


def _vinculo_valido(linha: object) -> TypeGuard[Vinculo]:
    """Cada chave estrangeira identifica tabela e coluna de origem e destino."""
    return (
        isinstance(linha, tuple)
        and len(linha) == 4
        and all(isinstance(campo, str) for campo in linha)
    )


class ResultadoEstrutura(TypedDict):
    banco: str
    tabelas: list[str]
    pendencias: list[str]


class RepositorioMySQL:
    def verificar_estrutura(self) -> ResultadoEstrutura:
        """Consulta apenas os metadados do banco selecionado no .env."""
        with conectar() as conexao:
            banco = conexao.database
            if not banco:
                raise ErroBanco("Nenhum banco selecionado. Confira DB_NAME no .env.")

            conexao.start_transaction(readonly=True)
            with conexao.cursor() as cursor:
                cursor.execute("""
                    SELECT c.table_name, c.column_name
                    FROM information_schema.columns c
                    JOIN information_schema.tables t
                      ON t.table_schema = c.table_schema AND t.table_name = c.table_name
                    WHERE c.table_schema = DATABASE() AND t.table_type = 'BASE TABLE'
                """)
                tabelas: dict[str, set[str]] = {}
                for tabela, coluna in cursor.fetchall():
                    if not isinstance(tabela, str) or not isinstance(coluna, str):
                        raise ErroBanco("O MySQL retornou um nome de tabela ou coluna inválido.")
                    tabelas.setdefault(tabela, set()).add(coluna)

                cursor.execute("""
                    SELECT table_name, column_name, referenced_table_name, referenced_column_name
                    FROM information_schema.key_column_usage
                    WHERE table_schema = DATABASE() AND referenced_table_schema = DATABASE()
                """)
                vinculos: set[Vinculo] = set()
                for linha in cursor.fetchall():
                    if not _vinculo_valido(linha):
                        raise ErroBanco("O MySQL retornou um vínculo inválido entre tabelas.")
                    vinculos.add(linha)

        pendencias = []
        for tabela, esperadas in COLUNAS_ESPERADAS.items():
            if tabela not in tabelas:
                pendencias.append(f"Falta a tabela {tabela}.")
                continue
            for coluna in sorted(esperadas - tabelas[tabela]):
                pendencias.append(f"Falta a coluna {tabela}.{coluna}.")

        for tabela, coluna, destino, chave in sorted(VINCULOS_ESPERADOS - vinculos):
            if coluna in tabelas.get(tabela, set()) and chave in tabelas.get(destino, set()):
                pendencias.append(f"Falta o vínculo de {tabela}.{coluna} para {destino}.{chave}.")

        return {"banco": banco, "tabelas": sorted(tabelas), "pendencias": pendencias}


if __name__ == "__main__":
    try:
        resultado = RepositorioMySQL().verificar_estrutura()
    except ErroBanco as erro:
        raise SystemExit(str(erro))
    except mysql.connector.Error as erro:
        raise SystemExit(f"Falha ao consultar a estrutura do MySQL ({erro.errno}).")

    print(f"Banco selecionado: {resultado['banco']}")
    print(f"Tabelas encontradas ({len(resultado['tabelas'])}): {', '.join(resultado['tabelas'])}")
    if resultado["pendencias"]:
        for pendencia in resultado["pendencias"]:
            print("-", pendencia)
        raise SystemExit(1)
    print("As sete tabelas de pacotes têm as colunas e os seis vínculos esperados.")
