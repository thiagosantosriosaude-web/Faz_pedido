# FazPedido: frontend

Três páginas em HTML, CSS e JavaScript puros, sem build, no visual do protótipo (PedeTasty).
Os dados vêm da API FastAPI da branch `API`.

| Página | Arquivo | O que faz |
|---|---|---|
| Cardápio e pedido | `index.html` | Mostra pacotes e combos, escolhe quantidades e sabores, envia o pedido |
| Gestão de pedidos | `pedidos.html` | Lista, aceita e cancela pedidos (atualiza a cada 20 s) |
| Estoque | `estoque.html` | Físico, reservado e disponível; registra entradas; mostra esgotados |

## Rodar

```bash
# 1. a API (na pasta do projeto da API)
uvicorn api.main:app --reload            # http://localhost:8000

# 2. o frontend (nesta pasta)
python3 -m http.server 8080              # http://localhost:8080
```

Sem MySQL à mão, use a API simulada: `node mock-api/server.js` (porta 8000, mesmas rotas `/api/...`).

Para apontar para outro servidor, defina antes dos scripts:
`<script>window.API_BASE = 'https://meu-servidor.com';</script>` ou mude `API_BASE` em `js/api.js`.
A API precisa liberar CORS para a origem do frontend (`CORS_ORIGINS` no `.env`).

## Contrato com a API

Todo acesso à API fica em `js/api.js`. Rotas e nomes de campos seguem o `api/main.py` e o `api/schemas.py`
da branch `API`. Se o `schemas.py` mudar, ajuste só as funções `ler...` e `montarPedido` desse arquivo.

Pontos que o grupo ainda pode revisar:

1. **Itens individuais (refrigerante):** existem no terminal (`main.py` da raiz), mas o `POST /api/pedidos` só aceita pacotes e combos. Por isso não aparecem no site.
2. **Combos e estoque:** os sabores saem das **unidades de fritura**, que só existem depois de abrir um pacote. A tela de estoque tem o botão "Abrir pacote" para isso.
3. **Dados do cliente:** a API só guarda `observacao`. Veja abaixo.

## Decisões do frontend

- A API só guarda `observacao` (até 500 caracteres). Nome, telefone, endereço e pagamento vão dentro dela, separados por ` | `, e a gestão de pedidos mostra cada trecho em uma linha.
- A taxa de entrega (`TAXA_ENTREGA` em `js/comum.js`) só aparece na tela. O `valor_total` da API não a inclui.
- Estoque baixo: `LIMITE_ESTOQUE_BAIXO` (5 pacotes) e `LIMITE_FRITURA_BAIXO` (10 unidades) em `js/comum.js`. A API não tem estoque mínimo.
- Combo: o cliente escolhe os sabores (soma igual à quantidade do combo), limitados às unidades de fritura disponíveis. O combo fica indisponível quando não há unidades suficientes.
- Ajuste manual (− e +): manda `quantidade = +1 ou -1` e o motivo "Ajuste manual pela tela de estoque".
- Cancelar pedido aceito oferece devolver os itens ao estoque (`retornar_itens_*_ids`).
- Fotos: `img/`. O cardápio escolhe a foto pelo nome do produto. Sem foto, mostra "Foto em breve".
