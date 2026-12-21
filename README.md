# Faz Pedido

Sistema de pedidos e controle de estoque (salgados em pacotes, combos e venda individual) com API REST em **FastAPI** e persistência em **MySQL**.

---

## Como rodar a API (1 comando):

### Pré-requisitos
- **Python 3.12+**
- **MySQL 8+** ligado na máquina

### Se você está baixando pela primeira vez (`git clone`):

```powershell
git clone https://github.com/thiagosantosriosaude-web/Faz_pedido
cd Faz_pedido
python rodar_api.py
```

### Se você já tem o projeto na máquina (`git pull`):

```powershell
git pull
python rodar_api.py
```

> **Já tem `.venv`, `.env` ou banco criado?** Sem problema: o `rodar_api.py` detecta o que já existe e **não apaga nem sobrescreve nada** — só instala o que faltar e sobe o servidor.

### O que vai acontecer na primeira vez:

O script `rodar_api.py` faz tudo automaticamente:
1. Cria o ambiente virtual `.venv` e instala as dependências da API (`fastapi`, `uvicorn`, `mysql-connector-python`, `python-dotenv`, `httpx`).
2. Pede os dados do seu MySQL local para gerar o arquivo `.env` *(o `.env` fica no `.gitignore` e nunca vai para o Git)*:
   - Em `DB_HOST [127.0.0.1]`, `DB_PORT [3306]`, `DB_USER [root]` e `DB_NAME [faz_pedido]`, **basta apertar Enter** para aceitar o padrão (ou digitar outro valor se o seu MySQL for diferente).
   - Em `DB_PASSWORD`, digite a senha do seu MySQL e aperte Enter *(os caracteres não aparecem na tela por segurança, é normal)*.
3. Cria automaticamente o banco `faz_pedido` e todas as 13 tabelas de `docs/estrutura-banco.sql` (sem mexer em dados já salvos).
4. Se o banco estiver vazio, pergunta se deseja cadastrar um cardápio inicial de exemplo (`S/n`) para você já testar tudo na hora.
5. Inicia o servidor FastAPI.

Quando subir, abra no navegador:
- **Testar todas as rotas (Swagger UI):** http://127.0.0.1:8000/docs
- **Confirmar se o banco conectou:** http://127.0.0.1:8000/api/saude

> Nas próximas vezes, é só rodar `python rodar_api.py` de novo que a API sobe direto em segundos, sem perguntar nada.

---

## Para quem está fazendo o Frontend:

A API roda em `http://127.0.0.1:8000` e já está com **CORS liberado** (`*` por padrão, configurável via `CORS_ORIGINS`), pronta para usar com `fetch()`:

```js
// Exemplo: buscar opções de pacotes com preços e estoque disponível
const resposta = await fetch("http://127.0.0.1:8000/api/opcoes-pacote?somente_disponiveis=true");
const opcoes = await resposta.json();
console.log(opcoes);
```

### Rotas principais:

| Método | Rota | Finalidade |
| --- | --- | --- |
| `GET` | `/api/saude` | Verificar funcionamento da API e conexão com o MySQL |
| `GET` | `/api/categorias` | Listar categorias |
| `GET` | `/api/produtos` | Listar produtos |
| `GET` | `/api/opcoes-pacote` | Consultar preços e disponibilidade em estoque |
| `GET` | `/api/cardapio` | Consultar categorias, produtos, pacotes e combos em 1 requisição |
| `POST` | `/api/pedidos` | Criar pedido (reserva estoque e persiste no banco) |
| `GET` | `/api/pedidos` | Listar pedidos (com filtro opcional `?situacao=...`) |
| `GET` | `/api/pedidos/{id}` | Consultar detalhes de um pedido |
| `PATCH` | `/api/pedidos/{id}/aceitar` | Aceitar pedido (baixa estoque físico e encerra reserva) |
| `PATCH` | `/api/pedidos/{id}/cancelar` | Cancelar pedido (libera reserva) |
| `GET` | `/api/estoque` | Consultar estoque físico, reservado e disponível |
| `POST` | `/api/estoque/entrada` | Registrar entrada de pacotes no estoque |

Exemplos completos de JSON de entrada/saída, códigos de erro HTTP e rotas extras estão em [`docs/api-contrato.md`](docs/api-contrato.md).

---

## Problemas comuns:

- **Erro 2003 (MySQL não responde):** verifique se o serviço do MySQL está iniciado na sua máquina e se `DB_HOST` / `DB_PORT` no `.env` estão certos.
- **Erro 1045 (usuário ou senha incorretos):** abra o arquivo `.env` na raiz do projeto e corrija `DB_USER` / `DB_PASSWORD` (ou apague o `.env` e rode `python rodar_api.py` novamente).
- **Porta 8000 ocupada:** rode `python rodar_api.py --port 8001`.

---

## Execução manual (opcional):

Se preferir configurar passo a passo sem usar `rodar_api.py`:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.exemplo .env
# Preencha DB_PASSWORD (e demais campos, se necessário) no arquivo .env
.venv\Scripts\python.exe -m api.setup_banco
.venv\Scripts\python.exe -m uvicorn api.main:app --reload
```

---

## Testes automatizados:

Para rodar toda a suíte de testes (regras de domínio, conexão MySQL, persistência e rotas da API):

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

---

## Estrutura do projeto:

- `api/` — Rotas FastAPI (`main.py`), schemas Pydantic (`schemas.py`) e inicialização do banco (`setup_banco.py`)
- `models/` — Classes de domínio (`Categoria`, `Produto`, `OpcaoPacote`, `Combo`, `Pedido`, etc.)
- `services/` — Regras de negócio de cardápio, estoque e pedidos
- `repositorios/` — Conexão (`banco.py`) e persistência transacional no MySQL (`repositorio_mysql.py`)
- `docs/` — Script SQL (`estrutura-banco.sql`) e contrato de integração para o frontend (`api-contrato.md`)
- `frontend/` — Interface web que consome a API
- `tests/` — Testes automatizados
- `rodar_api.py` — Script único de setup e inicialização da API
