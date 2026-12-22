# PedeTasty

Sistema de cardápio, pedidos e controle de estoque (salgados em pacotes, combos montáveis e venda individual) com API REST em **FastAPI**, interface web em `frontend/` e persistência em **MySQL**.

> **Nota sobre o nome do projeto:** a marca do sistema e da interface passou a se chamar **PedeTasty**. Para manter compatibilidade com quem já clonou o projeto e já possui `.env` e banco configurados, o nome do repositório (`Faz_pedido`) e o nome padrão do banco MySQL (`faz_pedido`) foram preservados intactos.

---

## Demo Interativa (teste rápido sem instalar nada)

Quer testar o fluxo completo do **PedeTasty** sem precisar configurar Python ou MySQL?

- **Online (GitHub Pages):** **[Abrir Demo do PedeTasty](https://thiagosantosriosaude-web.github.io/Faz_pedido/demo/)**
  *(Para ativar o link no GitHub: **Settings → Pages → Build and deployment → Source: Deploy from a branch → Branch `main` / `/ (root)`**.)*
- **Localmente:** basta abrir o arquivo [`demo/index.html`](demo/index.html) direto no navegador.

A demo usa a **mesma interface real** de `frontend/` com dados mockados em memória (`demo/mock-api.js`) e permite testar o ciclo completo:
1. Montar um pedido no **Cardápio** (pacotes e combos com escolha de sabores) e enviá-lo.
2. Abrir **Loja / Estoque** (já há um pedido pendente de exemplo + botão **`+ Simular pedido chegando`**).
3. **Aceitar** (baixa física no estoque) ou **Recusar** (libera a reserva imediatamente), testar **Entrada**, **Ajuste manual**, **Abrir pacote para fritura** e **Reiniciar demo** quando quiser.

> **Importante:** apenas a pasta `demo/` usa dados mockados. A pasta `frontend/` é 100% conectada à API FastAPI + MySQL real.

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
- **Sistema Web (PedeTasty — Cliente + Área da Loja):** http://127.0.0.1:8000/app
- **Testar todas as rotas (Swagger UI):** http://127.0.0.1:8000/docs
- **Confirmar se o banco conectou:** http://127.0.0.1:8000/api/saude

> Nas próximas vezes, é só rodar `python rodar_api.py` de novo que o servidor (API + Frontend) sobe direto em segundos, sem perguntar nada.

---

## Interface Web (`frontend/`)

O frontend em `frontend/` foi feito em **HTML, CSS e JavaScript puro** (sem Node/build, com fontes e fotos locais em `frontend/assets/`), funcionando em qualquer máquina de três formas:
1. **Direto pelo FastAPI (recomendado):** rode `python rodar_api.py` e abra `http://127.0.0.1:8000/app`.
2. **Live Server / servidor estático:** abra `frontend/index.html` com a API ligada em `http://127.0.0.1:8000`.
3. **Outra porta ou máquina na rede:** clique em *Configurar URL da API* no rodapé ou passe `?api=http://IP:PORTA` na URL.

### O que já está integrado com dados reais
- **Visão do Cliente:** Cardápio com pacotes e estoque em tempo real, montador interativo de combos (escolhendo sabores `para_fritura`) e envio de pedidos com reserva automática.
- **Visão Interna (`Loja / Estoque`):** Fila de pedidos (`Aguardando aceite` → **Aceitar** com baixa física ou **Recusar** liberando reserva, além de cancelamento com devolução de pedidos aceitos), painel completo de estoque (**Pacotes fechados**, **Unidades para fritura** e **Histórico de movimentações**) e ações de **Entrada**, **Ajuste manual** e **Abrir pacote para fritura**.

---

### Popular cardápio completo de demonstração no MySQL (opcional)

Se quiser preencher seu MySQL atual com todos os salgados fritos, assados, bebidas e combos (com todas as fotos de `frontend/assets/` aparecendo no cardápio real), sem apagar pedidos ou itens já salvos:

```powershell
.venv\Scripts\python.exe -m api.popular_cardapio_completo
```

---

## Para quem está integrando com a API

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
- `frontend/` — Interface web real (PedeTasty) que consome a API FastAPI + MySQL
- `demo/` — Demonstração interativa com dados mockados em memória (sem precisar de backend)
- `tests/` — Testes automatizados
- `rodar_api.py` — Script único de setup e inicialização da API
