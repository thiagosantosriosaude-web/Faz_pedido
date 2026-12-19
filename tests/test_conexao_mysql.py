"""Testes dos passos 7 a 9, sem usar o .env real ou gravar dados no MySQL."""

import os
import unittest
from unittest.mock import patch

import mysql.connector

from repositorios import ErroBanco, RepositorioMySQL, conectar


class TesteConexao(unittest.TestCase):
    def setUp(self):
        self.config: dict[str, str | None] = {
            "DB_HOST": "127.0.0.1",
            "DB_PORT": "3306",
            "DB_USER": "usuario_teste",
            "DB_PASSWORD": "senha_ficticia",
            "DB_NAME": "faz_pedido",
        }
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(patch("repositorios.banco.dotenv_values", return_value=self.config))
        self.driver = self.enterContext(patch("repositorios.banco.mysql.connector.connect"))

    def test_conexao_usa_configuracao_e_fecha_ao_sair(self):
        with conectar():
            self.driver.assert_called_once_with(
                host="127.0.0.1", port=3306, user="usuario_teste", password="senha_ficticia",
                database="faz_pedido", charset="utf8mb4", connection_timeout=5,
            )
        self.driver.return_value.__exit__.assert_called_once()

    def test_variavel_ausente(self):
        del self.config["DB_NAME"]
        with self.assertRaisesRegex(ErroBanco, "DB_NAME"):
            conectar()
        self.driver.assert_not_called()

    def test_porta_invalida(self):
        for porta in (None, "", "abc", "0", "65536"):
            with self.subTest(porta=porta):
                self.config["DB_PORT"] = porta
                with self.assertRaisesRegex(ErroBanco, "DB_PORT"):
                    conectar()
        self.driver.assert_not_called()

    def test_erro_do_driver_nao_revela_credenciais(self):
        self.driver.side_effect = mysql.connector.Error("usuario_teste senha_ficticia", errno=1045)
        with self.assertRaisesRegex(ErroBanco, "1045") as erro:
            conectar()
        self.assertNotIn("usuario_teste", str(erro.exception))
        self.assertNotIn("senha_ficticia", str(erro.exception))


class TesteEstruturaMySQL(unittest.TestCase):
    @patch("repositorios.repositorio_mysql.conectar")
    def test_reconhece_vinculo_existente(self, conectar_simulado):
        conexao = conectar_simulado.return_value.__enter__.return_value
        conexao.database = "faz_pedido"
        cursor = conexao.cursor.return_value.__enter__.return_value
        cursor.fetchall.side_effect = [
            [("categorias", "id"), ("produtos", "categoria_id")],
            [("produtos", "categoria_id", "categorias", "id")],
        ]
        resultado = RepositorioMySQL().verificar_estrutura()
        self.assertNotIn("Falta o vínculo de produtos.categoria_id para categorias.id.",
                         resultado["pendencias"])

    @patch("repositorios.repositorio_mysql.conectar")
    def test_rejeita_vinculo_com_formato_invalido(self, conectar_simulado):
        conexao = conectar_simulado.return_value.__enter__.return_value
        conexao.database = "faz_pedido"
        cursor = conexao.cursor.return_value.__enter__.return_value
        for linha in (
            {"table_name": "produtos"},
            ("produtos", "categoria_id", "categorias"),
            ("produtos", "categoria_id", "categorias", None),
        ):
            with self.subTest(linha=linha):
                cursor.fetchall.side_effect = [[], [linha]]
                with self.assertRaisesRegex(ErroBanco, "vínculo inválido"):
                    RepositorioMySQL().verificar_estrutura()

    @patch("repositorios.repositorio_mysql.conectar")
    def test_nome_de_tabela_invalido(self, conectar_simulado):
        conexao = conectar_simulado.return_value.__enter__.return_value
        conexao.database = "faz_pedido"
        cursor = conexao.cursor.return_value.__enter__.return_value
        cursor.fetchall.return_value = [(None, "id")]
        with self.assertRaisesRegex(ErroBanco, "nome de tabela ou coluna inválido"):
            RepositorioMySQL().verificar_estrutura()

    @patch("repositorios.repositorio_mysql.conectar")
    def test_sem_banco_selecionado(self, conectar_simulado):
        conexao = conectar_simulado.return_value.__enter__.return_value
        conexao.database = None
        with self.assertRaisesRegex(ErroBanco, "DB_NAME"):
            RepositorioMySQL().verificar_estrutura()
        conexao.cursor.assert_not_called()

    @patch("repositorios.repositorio_mysql.conectar")
    def test_identifica_tabela_coluna_e_vinculo_ausentes(self, conectar_simulado):
        conexao = conectar_simulado.return_value.__enter__.return_value
        conexao.database = "faz_pedido"
        cursor = conexao.cursor.return_value.__enter__.return_value
        cursor.fetchall.side_effect = [
            [("categorias", "id"), ("produtos", "id"), ("produtos", "categoria_id")],
            [],
        ]
        resultado = RepositorioMySQL().verificar_estrutura()
        conexao.start_transaction.assert_called_once_with(readonly=True)
        self.assertEqual(resultado["banco"], "faz_pedido")
        self.assertEqual(resultado["tabelas"], ["categorias", "produtos"])
        self.assertIn("Falta a tabela pedidos.", resultado["pendencias"])
        self.assertIn("Falta a coluna produtos.para_fritura.", resultado["pendencias"])
        self.assertIn("Falta o vínculo de produtos.categoria_id para categorias.id.",
                      resultado["pendencias"])
