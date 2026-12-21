"""Schemas Pydantic de entrada e saída da API Faz Pedido."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, PlainSerializer, field_validator, model_validator

ValorMonetario = Annotated[
    Decimal,
    PlainSerializer(lambda valor: float(valor), return_type=float, when_used="json"),
]


class ErroResponse(BaseModel):
    detail: str = Field(..., description="Mensagem explicativa do erro.")


# ============================= SAÚDE ==============================


class StatusBancoResponse(BaseModel):
    conectado: bool
    nome: str | None = None
    tabelas_ok: bool = False
    total_tabelas: int = 0
    pendencias: list[str] = Field(default_factory=list)
    erro: str | None = None


class SaudeResponse(BaseModel):
    status: str = Field(..., examples=["ok"])
    api: str = Field(..., examples=["online"])
    banco: StatusBancoResponse


# ============================ CARDÁPIO ============================


class CategoriaResponse(BaseModel):
    id: int
    nome: str
    descricao: str = ""
    ativo: bool


class ProdutoResponse(BaseModel):
    id: int
    nome: str
    descricao: str = ""
    ativo: bool
    categoria_id: int
    categoria_nome: str
    categoria_ativo: bool
    para_fritura: bool
    disponivel_para_venda: bool


class OpcaoPacoteResponse(BaseModel):
    id: int
    produto_id: int
    nome_produto: str
    descricao_produto: str = ""
    categoria_id: int
    categoria_nome: str
    unidades_por_pacote: int
    preco: ValorMonetario
    ativo: bool
    disponivel_para_venda: bool
    estoque_total: int
    estoque_reservado: int
    estoque_disponivel: int
    disponivel: bool


class ComboResponse(BaseModel):
    id: int
    nome: str
    quantidade: int
    preco: ValorMonetario
    descricao: str = ""
    ativo: bool


class CardapioResponse(BaseModel):
    categorias: list[CategoriaResponse]
    produtos: list[ProdutoResponse]
    opcoes_pacote: list[OpcaoPacoteResponse]
    combos: list[ComboResponse]


# ============================= PEDIDOS ============================


class ItemPacotePedidoCreate(BaseModel):
    opcao_pacote_id: int = Field(
        ..., gt=0, description="ID da opção de pacote cadastrada no cardápio."
    )
    quantidade: int = Field(..., gt=0, description="Quantidade de pacotes solicitada.")


class EscolhaComboCreate(BaseModel):
    produto_id: int = Field(
        ..., gt=0, description="ID do produto para fritura escolhido no combo."
    )
    quantidade: int = Field(..., gt=0, description="Quantidade de unidades desse produto.")


class ItemComboPedidoCreate(BaseModel):
    combo_id: int = Field(..., gt=0, description="ID do combo cadastrado.")
    escolhas: list[EscolhaComboCreate] = Field(
        ...,
        min_length=1,
        description="Produtos e quantidades que compõem o total do combo.",
    )


class PedidoCreate(BaseModel):
    observacao: str = Field(
        default="",
        max_length=500,
        description="Observações opcionais do pedido.",
    )
    itens_pacote: list[ItemPacotePedidoCreate] = Field(
        default_factory=list,
        description="Lista de pacotes solicitados no pedido.",
    )
    itens_combo: list[ItemComboPedidoCreate] = Field(
        default_factory=list,
        description="Lista opcional de combos solicitados no pedido.",
    )

    @model_validator(mode="after")
    def validar_itens_nao_vazios(self) -> "PedidoCreate":
        if not self.itens_pacote and not self.itens_combo:
            raise ValueError("O pedido precisa ter pelo menos um item")
        return self


class CancelarPedidoRequest(BaseModel):
    retornar_itens_pacote_ids: list[int] | None = Field(
        default=None,
        description=(
            "Opcional (apenas para pedidos já aceitos): IDs dos itens de pacote "
            "cujo estoque deve ser devolvido."
        ),
    )
    retornar_itens_combo_ids: list[int] | None = Field(
        default=None,
        description=(
            "Opcional (apenas para pedidos já aceitos): IDs dos itens de combo "
            "cujas unidades devem ser devolvidas."
        ),
    )


class ItemPacotePedidoResponse(BaseModel):
    id: int
    opcao_pacote_id: int
    nome_produto: str
    unidades_por_pacote: int
    quantidade_pacotes: int
    preco_unitario: ValorMonetario
    subtotal: ValorMonetario
    reserva_situacao: str | None = None


class EscolhaComboResponse(BaseModel):
    id: int
    produto_id: int
    nome_produto: str
    quantidade: int
    reserva_situacao: str | None = None


class ItemComboPedidoResponse(BaseModel):
    id: int
    combo_id: int
    nome_combo: str
    quantidade_total: int
    preco: ValorMonetario
    escolhas: list[EscolhaComboResponse] = Field(default_factory=list)


class PedidoResponse(BaseModel):
    id: int
    data_hora: datetime
    situacao: str
    valor_total: ValorMonetario
    observacao: str = ""
    itens_pacote: list[ItemPacotePedidoResponse] = Field(default_factory=list)
    itens_combo: list[ItemComboPedidoResponse] = Field(default_factory=list)


# ============================= ESTOQUE ============================


class EstoquePacoteResponse(BaseModel):
    opcao_pacote_id: int
    produto_id: int
    nome_produto: str
    categoria_id: int
    categoria_nome: str
    unidades_por_pacote: int
    preco: ValorMonetario
    ativo: bool
    disponivel_para_venda: bool
    quantidade_total: int
    quantidade_reservada: int
    quantidade_disponivel: int


class EstoqueUnidadeResponse(BaseModel):
    produto_id: int
    nome_produto: str
    categoria_id: int
    categoria_nome: str
    ativo: bool
    disponivel_para_venda: bool
    quantidade_total: int
    quantidade_reservada: int
    quantidade_disponivel: int


class EstoqueResumoResponse(BaseModel):
    pacotes: list[EstoquePacoteResponse]
    unidades_fritura: list[EstoqueUnidadeResponse] = Field(default_factory=list)


class EntradaEstoqueCreate(BaseModel):
    opcao_pacote_id: int = Field(
        ..., gt=0, description="ID da opção de pacote que receberá entrada."
    )
    quantidade: int = Field(
        ..., gt=0, description="Quantidade inteira positiva de pacotes a adicionar."
    )
    motivo: str = Field(
        default="",
        max_length=500,
        description="Motivo ou observação opcional da entrada de estoque.",
    )


class EntradaEstoqueResponse(BaseModel):
    opcao_pacote_id: int
    produto_id: int
    nome_produto: str
    unidades_por_pacote: int
    quantidade_adicionada: int
    quantidade_total: int
    quantidade_reservada: int
    quantidade_disponivel: int
    motivo: str


class AjusteEstoqueCreate(BaseModel):
    opcao_pacote_id: int = Field(..., gt=0, description="ID da opção de pacote.")
    quantidade: int = Field(
        ...,
        description="Variação inteira diferente de zero (positiva ou negativa).",
    )
    motivo: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Motivo obrigatório do ajuste de estoque.",
    )

    @field_validator("quantidade")
    @classmethod
    def validar_quantidade_nao_zero(cls, valor: int) -> int:
        if valor == 0:
            raise ValueError("O ajuste deve ser um número inteiro diferente de zero")
        return valor

    @field_validator("motivo")
    @classmethod
    def validar_motivo_obrigatorio(cls, valor: str) -> str:
        if not valor.strip():
            raise ValueError("O motivo do ajuste é obrigatório")
        return valor.strip()


class AjusteEstoqueResponse(BaseModel):
    opcao_pacote_id: int
    produto_id: int
    nome_produto: str
    unidades_por_pacote: int
    variacao_pacotes: int
    quantidade_total: int
    quantidade_reservada: int
    quantidade_disponivel: int
    motivo: str


class AbrirPacoteCreate(BaseModel):
    opcao_pacote_id: int = Field(
        ..., gt=0, description="ID da opção de pacote fechado a abrir para fritura."
    )


class AbrirPacoteResponse(BaseModel):
    opcao_pacote_id: int
    produto_id: int
    nome_produto: str
    unidades_adicionadas: int
    pacotes_restantes: int
    unidades_fritura_total: int


class MovimentacaoEstoqueResponse(BaseModel):
    id: int
    data_hora: datetime
    tipo: str
    produto_id: int | None = None
    nome_produto: str | None = None
    opcao_pacote_id: int | None = None
    variacao_pacotes: int = 0
    variacao_unidades: int = 0
    motivo: str = ""
    pedido_id: int | None = None
