"""API REST em FastAPI do sistema PedeTasty (repositório Faz Pedido).

Execução local:
    uvicorn api.main:app --reload
"""

import os
from pathlib import Path
from typing import Annotated

import mysql.connector
from fastapi import Body, Depends, FastAPI, Path as ApiPath, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from api.schemas import (
    AbrirPacoteCreate,
    AbrirPacoteResponse,
    AjusteEstoqueCreate,
    AjusteEstoqueResponse,
    CancelarPedidoRequest,
    CardapioResponse,
    CategoriaResponse,
    ComboResponse,
    EntradaEstoqueCreate,
    EntradaEstoqueResponse,
    ErroResponse,
    EstoqueResumoResponse,
    MovimentacaoEstoqueResponse,
    OpcaoPacoteResponse,
    PedidoCreate,
    PedidoResponse,
    ProdutoResponse,
    SaudeResponse,
    StatusBancoResponse,
)
from repositorios import (
    ErroBanco,
    ErroConflitoNegocio,
    ErroRecursoNaoEncontrado,
    RepositorioMySQL,
)


def _obter_origens_cors() -> list[str]:
    bruto = os.environ.get("CORS_ORIGINS", "*").strip()
    if not bruto or bruto == "*":
        return ["*"]
    return [origem.strip() for origem in bruto.split(",") if origem.strip()]


def obter_repositorio() -> RepositorioMySQL:
    return RepositorioMySQL()


RepositorioDep = Annotated[RepositorioMySQL, Depends(obter_repositorio)]

app = FastAPI(
    title="PedeTasty API",
    description=(
        "API REST do PedeTasty para consulta de cardápio e preços, registro e gestão de pedidos "
        "(envio com reserva, aceite e cancelamento) e controle de estoque com "
        "persistência em MySQL."
    ),
    version="1.0.0",
)

origens_cors = _obter_origens_cors()
app.add_middleware(
    CORSMiddleware,
    allow_origins=origens_cors,
    allow_credentials=origens_cors != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

PASTA_FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
if PASTA_FRONTEND.is_dir():
    app.mount(
        "/app",
        StaticFiles(directory=str(PASTA_FRONTEND), html=True),
        name="frontend",
    )


# ======================= TRATAMENTO DE ERROS ======================


@app.exception_handler(ErroRecursoNaoEncontrado)
async def tratar_nao_encontrado(
    _request: Request, exc: ErroRecursoNaoEncontrado
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": str(exc)},
    )


@app.exception_handler(ErroConflitoNegocio)
async def tratar_conflito(_request: Request, exc: ErroConflitoNegocio) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": str(exc)},
    )


@app.exception_handler(ValueError)
async def tratar_erro_validacao(_request: Request, exc: ValueError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"detail": str(exc)},
    )


@app.exception_handler(ErroBanco)
async def tratar_erro_banco(_request: Request, exc: ErroBanco) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": str(exc)},
    )


@app.exception_handler(mysql.connector.Error)
async def tratar_erro_mysql(
    _request: Request, exc: mysql.connector.Error
) -> JSONResponse:
    codigo = getattr(exc, "errno", None)
    sufixo = f" ({codigo})" if codigo else ""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": f"Erro ao executar operação no banco de dados MySQL{sufixo}."},
    )


# ============================= SAÚDE ==============================


@app.get("/", include_in_schema=False)
def raiz():
    return {
        "mensagem": "PedeTasty API está no ar.",
        "frontend": "/app",
        "documentacao_interativa": "/docs",
        "redoc": "/redoc",
        "saude": "/api/saude",
    }


@app.get(
    "/api/saude",
    tags=["Saúde"],
    summary="Verificar funcionamento da API e conexão com o MySQL",
    response_model=SaudeResponse,
    responses={503: {"model": SaudeResponse, "description": "Banco indisponível"}},
)
def verificar_saude(repositorio: RepositorioDep):
    try:
        banco = repositorio.verificar_saude()
    except ErroBanco as erro:
        resposta = SaudeResponse(
            status="erro",
            api="online",
            banco=StatusBancoResponse(conectado=False, erro=str(erro)),
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=resposta.model_dump(),
        )
    except mysql.connector.Error as erro:
        codigo = getattr(erro, "errno", None)
        resposta = SaudeResponse(
            status="erro",
            api="online",
            banco=StatusBancoResponse(
                conectado=False,
                erro=f"Falha ao consultar o MySQL ({codigo}).",
            ),
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=resposta.model_dump(),
        )

    status_geral = "ok" if banco["tabelas_ok"] else "atencao"
    return SaudeResponse(
        status=status_geral,
        api="online",
        banco=StatusBancoResponse(**banco),
    )


# ============================ CARDÁPIO ============================


@app.get(
    "/api/categorias",
    tags=["Cardápio"],
    summary="Listar categorias",
    response_model=list[CategoriaResponse],
)
def listar_categorias(
    repositorio: RepositorioDep,
    somente_ativas: bool = Query(
        default=False,
        description="Se true, retorna apenas categorias ativas.",
    ),
):
    return repositorio.listar_categorias(somente_ativas=somente_ativas)


@app.get(
    "/api/produtos",
    tags=["Cardápio"],
    summary="Listar produtos",
    response_model=list[ProdutoResponse],
)
def listar_produtos(
    repositorio: RepositorioDep,
    categoria_id: int | None = Query(
        default=None, gt=0, description="Filtra produtos por ID da categoria."
    ),
    somente_ativos: bool = Query(
        default=False,
        description="Se true, retorna apenas produtos ativos em categorias ativas.",
    ),
    para_fritura: bool | None = Query(
        default=None,
        description="Filtra produtos para fritura (true) ou venda individual (false).",
    ),
):
    return repositorio.listar_produtos(
        categoria_id=categoria_id,
        somente_ativos=somente_ativos,
        para_fritura=para_fritura,
    )


@app.get(
    "/api/opcoes-pacote",
    tags=["Cardápio"],
    summary="Consultar preços e disponibilidade de pacotes",
    response_model=list[OpcaoPacoteResponse],
)
def listar_opcoes_pacote(
    repositorio: RepositorioDep,
    produto_id: int | None = Query(
        default=None, gt=0, description="Filtra opções por ID do produto."
    ),
    categoria_id: int | None = Query(
        default=None, gt=0, description="Filtra opções por ID da categoria."
    ),
    somente_ativos: bool = Query(
        default=False,
        description="Se true, retorna apenas opções ativas com produto e categoria ativos.",
    ),
    somente_disponiveis: bool = Query(
        default=False,
        description="Se true, retorna apenas opções ativas e com estoque disponível > 0.",
    ),
):
    return repositorio.listar_opcoes_pacote(
        produto_id=produto_id,
        categoria_id=categoria_id,
        somente_ativos=somente_ativos,
        somente_disponiveis=somente_disponiveis,
    )


@app.get(
    "/api/combos",
    tags=["Cardápio"],
    summary="Listar combos",
    response_model=list[ComboResponse],
)
def listar_combos(
    repositorio: RepositorioDep,
    somente_ativos: bool = Query(
        default=False,
        description="Se true, retorna apenas combos ativos.",
    ),
):
    return repositorio.listar_combos(somente_ativos=somente_ativos)


@app.get(
    "/api/cardapio",
    tags=["Cardápio"],
    summary="Consultar cardápio completo em uma única requisição",
    response_model=CardapioResponse,
)
def consultar_cardapio(
    repositorio: RepositorioDep,
    somente_ativos: bool = Query(
        default=True,
        description="Por padrão retorna apenas itens ativos para exibição no cardápio.",
    ),
):
    return CardapioResponse(
        categorias=repositorio.listar_categorias(somente_ativas=somente_ativos),
        produtos=repositorio.listar_produtos(somente_ativos=somente_ativos),
        opcoes_pacote=repositorio.listar_opcoes_pacote(somente_ativos=somente_ativos),
        combos=repositorio.listar_combos(somente_ativos=somente_ativos),
    )


# ============================= PEDIDOS ============================


@app.post(
    "/api/pedidos",
    tags=["Pedidos"],
    summary="Criar pedido",
    status_code=status.HTTP_201_CREATED,
    response_model=PedidoResponse,
    responses={
        400: {"model": ErroResponse, "description": "Dados inválidos"},
        404: {"model": ErroResponse, "description": "Produto, pacote ou combo não encontrado"},
        409: {"model": ErroResponse, "description": "Estoque insuficiente ou item desativado"},
    },
)
def criar_pedido(dados: PedidoCreate, repositorio: RepositorioDep):
    return repositorio.criar_pedido(
        itens_pacote=[item.model_dump() for item in dados.itens_pacote],
        observacao=dados.observacao,
        itens_combo=[combo.model_dump() for combo in dados.itens_combo],
    )


@app.get(
    "/api/pedidos",
    tags=["Pedidos"],
    summary="Listar pedidos",
    response_model=list[PedidoResponse],
)
def listar_pedidos(
    repositorio: RepositorioDep,
    situacao: str | None = Query(
        default=None,
        description="Filtra por situação: 'aguardando aceite', 'aceito' ou 'cancelado'.",
    ),
):
    return repositorio.listar_pedidos(situacao=situacao)


@app.get(
    "/api/pedidos/{id}",
    tags=["Pedidos"],
    summary="Consultar pedido por ID",
    response_model=PedidoResponse,
    responses={404: {"model": ErroResponse, "description": "Pedido não encontrado"}},
)
def consultar_pedido(
    repositorio: RepositorioDep,
    id: int = ApiPath(..., gt=0, description="ID do pedido."),
):
    return repositorio.consultar_pedido(id)


@app.patch(
    "/api/pedidos/{id}/aceitar",
    tags=["Pedidos"],
    summary="Aceitar pedido e confirmar baixa no estoque",
    response_model=PedidoResponse,
    responses={
        404: {"model": ErroResponse, "description": "Pedido não encontrado"},
        409: {"model": ErroResponse, "description": "Pedido não está aguardando aceite"},
    },
)
def aceitar_pedido(
    repositorio: RepositorioDep,
    id: int = ApiPath(..., gt=0, description="ID do pedido a aceitar."),
):
    return repositorio.aceitar_pedido(id)


@app.patch(
    "/api/pedidos/{id}/cancelar",
    tags=["Pedidos"],
    summary="Cancelar pedido e liberar reservas",
    response_model=PedidoResponse,
    responses={
        400: {"model": ErroResponse, "description": "Itens de devolução inválidos"},
        404: {"model": ErroResponse, "description": "Pedido não encontrado"},
        409: {"model": ErroResponse, "description": "Conflito de situação do pedido"},
    },
)
def cancelar_pedido(
    repositorio: RepositorioDep,
    id: Annotated[int, ApiPath(gt=0, description="ID do pedido a cancelar.")],
    dados: Annotated[CancelarPedidoRequest | None, Body()] = None,
):
    return repositorio.cancelar_pedido(
        id,
        retornar_itens_pacote_ids=dados.retornar_itens_pacote_ids if dados else None,
        retornar_itens_combo_ids=dados.retornar_itens_combo_ids if dados else None,
    )


# ============================= ESTOQUE ============================


@app.get(
    "/api/estoque",
    tags=["Estoque"],
    summary="Consultar estoque (físico, reservado e disponível)",
    response_model=EstoqueResumoResponse,
)
def consultar_estoque(
    repositorio: RepositorioDep,
    produto_id: int | None = Query(
        default=None, gt=0, description="Filtra o estoque por ID do produto."
    ),
    somente_ativos: bool = Query(
        default=False,
        description="Se true, exibe apenas itens ativos.",
    ),
):
    return repositorio.consultar_estoque(
        produto_id=produto_id,
        somente_ativos=somente_ativos,
    )


@app.post(
    "/api/estoque/entrada",
    tags=["Estoque"],
    summary="Registrar entrada de pacotes no estoque",
    status_code=status.HTTP_201_CREATED,
    response_model=EntradaEstoqueResponse,
    responses={
        400: {"model": ErroResponse, "description": "Quantidade inválida"},
        404: {"model": ErroResponse, "description": "Opção de pacote não encontrada"},
    },
)
def registrar_entrada_estoque(
    dados: EntradaEstoqueCreate,
    repositorio: RepositorioDep,
):
    return repositorio.registrar_entrada_estoque(
        opcao_pacote_id=dados.opcao_pacote_id,
        quantidade=dados.quantidade,
        motivo=dados.motivo,
    )


@app.post(
    "/api/estoque/ajuste",
    tags=["Estoque"],
    summary="Registrar ajuste manual de pacotes no estoque",
    response_model=AjusteEstoqueResponse,
    responses={
        400: {"model": ErroResponse, "description": "Dados do ajuste inválidos"},
        404: {"model": ErroResponse, "description": "Opção de pacote não encontrada"},
        409: {"model": ErroResponse, "description": "Ajuste deixaria saldo abaixo do reservado"},
    },
)
def ajustar_estoque_pacotes(
    dados: AjusteEstoqueCreate,
    repositorio: RepositorioDep,
):
    return repositorio.ajustar_estoque_pacotes(
        opcao_pacote_id=dados.opcao_pacote_id,
        quantidade=dados.quantidade,
        motivo=dados.motivo,
    )


@app.post(
    "/api/estoque/abrir-pacote",
    tags=["Estoque"],
    summary="Abrir um pacote fechado para unidades de fritura",
    response_model=AbrirPacoteResponse,
    responses={
        404: {"model": ErroResponse, "description": "Opção de pacote não encontrada"},
        409: {"model": ErroResponse, "description": "Sem pacote disponível para abertura"},
    },
)
def abrir_pacote_estoque(
    dados: AbrirPacoteCreate,
    repositorio: RepositorioDep,
):
    return repositorio.abrir_pacote_estoque(dados.opcao_pacote_id)


@app.get(
    "/api/estoque/movimentacoes",
    tags=["Estoque"],
    summary="Listar histórico de movimentações do estoque",
    response_model=list[MovimentacaoEstoqueResponse],
)
def listar_movimentacoes_estoque(
    repositorio: RepositorioDep,
    limite: int = Query(
        default=50,
        ge=1,
        le=500,
        description="Quantidade máxima de movimentações retornadas.",
    ),
    opcao_pacote_id: int | None = Query(
        default=None, gt=0, description="Filtra por ID da opção de pacote."
    ),
    produto_id: int | None = Query(
        default=None, gt=0, description="Filtra por ID do produto."
    ),
):
    return repositorio.listar_movimentacoes_estoque(
        limite=limite,
        opcao_pacote_id=opcao_pacote_id,
        produto_id=produto_id,
    )
