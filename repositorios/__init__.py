"""Acesso ao MySQL e conferência da estrutura do Faz Pedido."""

from importlib import import_module
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .banco import ErroBanco, conectar
    from .repositorio_mysql import (
        ErroConflitoNegocio,
        ErroRecursoNaoEncontrado,
        RepositorioMySQL,
    )

__all__ = [
    "ErroBanco",
    "ErroConflitoNegocio",
    "ErroRecursoNaoEncontrado",
    "RepositorioMySQL",
    "conectar",
]


def __getattr__(nome: str):
    # Carregar sob demanda evita executar o módulo duas vezes ao usar python -m.
    if nome not in __all__:
        raise AttributeError(f"O pacote {__name__!r} não possui o atributo {nome!r}.")
    modulo = (
        ".repositorio_mysql"
        if nome in {"RepositorioMySQL", "ErroRecursoNaoEncontrado", "ErroConflitoNegocio"}
        else ".banco"
    )
    return getattr(import_module(modulo, __name__), nome)
