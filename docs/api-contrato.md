# Contrato da API — PedeTasty

Documentação prática para integração do **Frontend** (`frontend/`) com a API FastAPI (repositório `Faz_pedido` / banco `faz_pedido`).

## Como executar localmente

### Opção rápida (recomendada após `git clone`)

```powershell
python rodar_api.py
```

Esse comando cria o `.venv`, instala as dependências, ajuda a preencher o `.env`, cria automaticamente o banco/tabelas no MySQL e sobe a API.

### Opção manual

1. Configure o arquivo `.env` na raiz do projeto (use `.env.exemplo` como base).
2. Inicie o servidor da API:

```powershell
uvicorn api.main:app --reload
```

- **URL base local:** `http://127.0.0.1:8000`
- **Documentação interativa (Swagger UI):** `http://127.0.0.1:8000/docs`
- **Documentação alternativa (ReDoc):** `http://127.0.0.1:8000/redoc`

> **CORS:** A API já vem com CORS habilitado (`*` por padrão, configurável via variável de ambiente `CORS_ORIGINS`), permitindo chamadas via `fetch()` a partir do Live Server, Vite ou arquivos locais.

---

## Padrão de respostas e erros

- Valores monetários são retornados como números JSON (`22.5`, `45.0`) para facilitar formatação no JavaScript (`Intl.NumberFormat`), mantendo cálculo exato com `Decimal` no servidor.
- Todos os erros seguem o formato padrão do FastAPI:

```json
{
  "detail": "Mensagem explicativa em português"
}
```

| Código HTTP | Significado |
| --- | --- |
| `200` | Requisição concluída com sucesso |
| `201` | Recurso criado (novo pedido ou entrada de estoque) |
| `400` | Dados inválidos pela regra de negócio |
| `404` | Recurso não encontrado (pedido, pacote, produto ou combo) |
| `409` | Conflito de estado (estoque insuficiente, item desativado ou pedido já aceito/cancelado) |
| `422` | Erro de validação no formato/tipos do JSON enviado |
| `503` | Banco de dados MySQL indisponível ou `.env` incompleto |

---

## Rotas principais

### 1. Saúde

#### `GET /api/saude`
Verifica se a API está no ar e se a conexão/estrutura do MySQL está válida.

```json
{
  "status": "ok",
  "api": "online",
  "banco": {
    "conectado": true,
    "nome": "faz_pedido",
    "tabelas_ok": true,
    "total_tabelas": 13,
    "pendencias": [],
    "erro": null
  }
}
```

---

### 2. Cardápio e preços

#### `GET /api/categorias`
Query params opcionais: `somente_ativas=true|false`

```json
[
  {
    "id": 1,
    "nome": "Salgados",
    "descricao": "Fritos na hora ou pacotes",
    "ativo": true
  }
]
```

#### `GET /api/produtos`
Query params opcionais: `categoria_id`, `somente_ativos=true|false`, `para_fritura=true|false`

```json
[
  {
    "id": 1,
    "nome": "Coxinha de Frango",
    "descricao": "Massa tradicional",
    "ativo": true,
    "categoria_id": 1,
    "categoria_nome": "Salgados",
    "categoria_ativo": true,
    "para_fritura": true,
    "disponivel_para_venda": true
  }
]
```

#### `GET /api/opcoes-pacote`
Retorna preços, dados do produto/categoria e disponibilidade em tempo real.
Query params opcionais: `produto_id`, `categoria_id`, `somente_ativos=true|false`, `somente_disponiveis=true|false`

```json
[
  {
    "id": 1,
    "produto_id": 1,
    "nome_produto": "Coxinha de Frango",
    "descricao_produto": "Massa tradicional",
    "categoria_id": 1,
    "categoria_nome": "Salgados",
    "unidades_por_pacote": 25,
    "preco": 22.5,
    "ativo": true,
    "disponivel_para_venda": true,
    "estoque_total": 4,
    "estoque_reservado": 1,
    "estoque_disponivel": 3,
    "disponivel": true
  }
]
```

#### Rotas complementares de cardápio
- `GET /api/combos?somente_ativos=true` — Lista combos cadastrados.
- `GET /api/cardapio?somente_ativos=true` — Retorna `categorias`, `produtos`, `opcoes_pacote` e `combos` em uma única requisição.

---

### 3. Pedidos

#### `POST /api/pedidos` (`201 Created`)
Registra o pedido no banco com situação `"aguardando aceite"` e **reserva** o estoque sem descontar o saldo físico até o aceite.

Payload (pacotes):
```json
{
  "observacao": "Entregar bem quente",
  "itens_pacote": [
    { "opcao_pacote_id": 1, "quantidade": 2 }
  ]
}
```

Payload opcional com combos (pode ser enviado junto com `itens_pacote` ou separado):
```json
{
  "observacao": "",
  "itens_pacote": [],
  "itens_combo": [
    {
      "combo_id": 1,
      "escolhas": [
        { "produto_id": 1, "quantidade": 10 },
        { "produto_id": 2, "quantidade": 10 }
      ]
    }
  ]
}
```

Resposta:
```json
{
  "id": 1,
  "data_hora": "2026-12-19T23:35:00",
  "situacao": "aguardando aceite",
  "valor_total": 45.0,
  "observacao": "Entregar bem quente",
  "itens_pacote": [
    {
      "id": 1,
      "opcao_pacote_id": 1,
      "nome_produto": "Coxinha de Frango",
      "unidades_por_pacote": 25,
      "quantidade_pacotes": 2,
      "preco_unitario": 22.5,
      "subtotal": 45.0,
      "reserva_situacao": "ativa"
    }
  ],
  "itens_combo": []
}
```

#### `GET /api/pedidos`
Lista pedidos do mais recente para o mais antigo (já incluindo seus itens).
Query param opcional: `situacao` (`aguardando aceite`, `aceito` ou `cancelado`).

#### `GET /api/pedidos/{id}`
Retorna os detalhes completos de um pedido específico.

#### `PATCH /api/pedidos/{id}/aceitar`
Não requer body. Confirma o pedido (`situacao = "aceito"`), desconta o estoque físico, marca as reservas como `"confirmada"` e registra a movimentação no histórico.

#### `PATCH /api/pedidos/{id}/cancelar`
- **Pedido `aguardando aceite`:** não requer body. Libera as reservas (`"liberada"`) sem alterar o estoque físico e muda o pedido para `"cancelado"`.
- **Pedido `aceito` (opcional):** aceita body especificando quais itens retornam ao estoque (pode ser lista vazia):
  ```json
  {
    "retornar_itens_pacote_ids": [1],
    "retornar_itens_combo_ids": []
  }
  ```

---

### 4. Estoque

#### `GET /api/estoque`
Query params opcionais: `produto_id`, `somente_ativos=true|false`

```json
{
  "pacotes": [
    {
      "opcao_pacote_id": 1,
      "produto_id": 1,
      "nome_produto": "Coxinha de Frango",
      "categoria_id": 1,
      "categoria_nome": "Salgados",
      "unidades_por_pacote": 25,
      "preco": 22.5,
      "ativo": true,
      "disponivel_para_venda": true,
      "quantidade_total": 5,
      "quantidade_reservada": 2,
      "quantidade_disponivel": 3
    }
  ],
  "unidades_fritura": [
    {
      "produto_id": 1,
      "nome_produto": "Coxinha de Frango",
      "categoria_id": 1,
      "categoria_nome": "Salgados",
      "ativo": true,
      "disponivel_para_venda": true,
      "quantidade_total": 25,
      "quantidade_reservada": 0,
      "quantidade_disponivel": 25
    }
  ]
}
```

#### `POST /api/estoque/entrada` (`201 Created`)
Registra entrada de pacotes no estoque e grava movimentação.

Payload:
```json
{
  "opcao_pacote_id": 1,
  "quantidade": 5,
  "motivo": "Reposição de produção"
}
```

#### Rotas complementares de estoque
- `POST /api/estoque/ajuste` — Ajuste positivo ou negativo com `motivo` obrigatório (impede ficar negativo ou abaixo do reservado).
- `POST /api/estoque/abrir-pacote` — Abre 1 pacote fechado e converte em unidades para fritura.
- `GET /api/estoque/movimentacoes?limite=50` — Histórico de entradas, saídas, ajustes, aberturas e devoluções.
