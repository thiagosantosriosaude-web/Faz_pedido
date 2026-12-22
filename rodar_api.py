"""Script único para preparar o ambiente e iniciar a API e o Frontend do PedeTasty.

Ideal para quem acabou de dar `git clone`:
    python rodar_api.py

Ele automaticamente:
1. Cria o ambiente virtual `.venv` (se ainda não existir);
2. Instala as dependências necessárias da API;
3. Cria o arquivo `.env` de forma interativa (se ainda não existir);
4. Cria o banco e as tabelas no MySQL usando `docs/estrutura-banco.sql`
(e oferece cadastrar um cardápio inicial de exemplo se estiver vazio);
5. Sobe o servidor FastAPI com Uvicorn.
"""

import argparse
import os
import subprocess
import sys
from getpass import getpass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
VENV_DIR = RAIZ / ".venv"
ARQUIVO_ENV = RAIZ / ".env"
ARQUIVO_ENV_EXEMPLO = RAIZ / ".env.exemplo"

VARIAVEIS_OBRIGATORIAS = ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME")
DEPENDENCIAS_API = (
    "fastapi",
    "uvicorn",
    "mysql-connector-python",
    "python-dotenv",
    "httpx",
)


def obter_python_venv(venv_dir: Path = VENV_DIR) -> Path:
    if os.name == "nt":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def ler_arquivo_env(caminho: Path) -> dict[str, str]:
    """Lê pares CHAVE=VALOR de um arquivo .env usando apenas biblioteca padrão."""
    valores: dict[str, str] = {}
    if not caminho.exists():
        return valores
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        limpa = linha.strip()
        if not limpa or limpa.startswith("#") or "=" not in limpa:
            continue
        chave, valor = limpa.split("=", 1)
        chave = chave.strip()
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in ("'", '"'):
            valor = valor[1:-1]
        valores[chave] = valor
    return valores


def salvar_arquivo_env(caminho: Path, valores: dict[str, str]) -> None:
    linhas = [f"{chave}={valores.get(chave, '')}" for chave in VARIAVEIS_OBRIGATORIAS]
    for chave, valor in valores.items():
        if chave not in VARIAVEIS_OBRIGATORIAS:
            linhas.append(f"{chave}={valor}")
    caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def garantir_venv() -> Path:
    python_venv = obter_python_venv()
    if python_venv.exists():
        return python_venv

    print("[1/4] Criando ambiente virtual em .venv ...")
    subprocess.run([sys.executable, "-m", "venv", str(VENV_DIR)], check=True)
    return python_venv


def garantir_dependencias(python_venv: Path) -> None:
    verificacao = subprocess.run(
        [
            str(python_venv),
            "-c",
            "import fastapi, uvicorn, mysql.connector, dotenv",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    if verificacao.returncode == 0:
        print("[2/4] Dependências da API já estão instaladas.")
        return

    print("[2/4] Instalando dependências da API na .venv ...")
    subprocess.run(
        [str(python_venv), "-m", "pip", "install", *DEPENDENCIAS_API],
        check=True,
    )


def garantir_env() -> None:
    atual = ler_arquivo_env(ARQUIVO_ENV)
    faltando = [k for k in VARIAVEIS_OBRIGATORIAS if not atual.get(k, "").strip()]
    if not faltando:
        print("[3/4] Arquivo .env já configurado.")
        return

    print("[3/4] Configurando conexão com o MySQL (.env)...")
    print("      (O arquivo .env fica no .gitignore e não vai para o Git.)")
    padroes = {
        "DB_HOST": "127.0.0.1",
        "DB_PORT": "3306",
        "DB_USER": "root",
        "DB_NAME": "faz_pedido",
    }
    padroes.update({k: v for k, v in ler_arquivo_env(ARQUIVO_ENV_EXEMPLO).items() if v})
    padroes.update({k: v for k, v in atual.items() if v})

    novo = dict(atual)
    for chave in ("DB_HOST", "DB_PORT", "DB_USER", "DB_NAME"):
        sugestao = padroes.get(chave, "")
        entrada = input(f"  {chave} [{sugestao}]: ").strip()
        novo[chave] = entrada or sugestao

    if not novo.get("DB_PASSWORD", "").strip():
        while True:
            senha = getpass("  DB_PASSWORD (digite a senha do MySQL): ")
            if senha.strip():
                novo["DB_PASSWORD"] = senha
                break
            print("  A senha não pode ficar vazia (exigido por repositorios/banco.py).")

    salvar_arquivo_env(ARQUIVO_ENV, novo)
    print(f"[OK] Arquivo {ARQUIVO_ENV.name} salvo com sucesso.")


def preparar_banco(
    python_venv: Path,
    com_exemplos: bool = False,
    sem_exemplos: bool = False,
) -> bool:
    print("[4/4] Verificando banco de dados e tabelas no MySQL ...")
    cmd = [str(python_venv), "-m", "api.setup_banco"]
    if com_exemplos:
        cmd.append("--com-exemplos")
    elif sem_exemplos:
        cmd.append("--sem-exemplos")

    resultado = subprocess.run(cmd, check=False, cwd=str(RAIZ))
    return resultado.returncode == 0


def iniciar_servidor(
    python_venv: Path,
    host: str,
    port: int,
    reload: bool,
) -> int:
    print("\n" + "=" * 56)
    print("PedeTasty API + Frontend iniciando!")
    print(f"  Frontend (PedeTasty):   http://{host}:{port}/app")
    print(f"  Swagger (testar rotas): http://{host}:{port}/docs")
    print(f"  Saúde / banco:          http://{host}:{port}/api/saude")
    print("  Pressione CTRL+C para encerrar.")
    print("=" * 56 + "\n")

    cmd = [
        str(python_venv),
        "-m",
        "uvicorn",
        "api.main:app",
        "--host",
        host,
        "--port",
        str(port),
    ]
    if reload:
        cmd.append("--reload")

    try:
        return subprocess.run(cmd, check=False, cwd=str(RAIZ)).returncode
    except KeyboardInterrupt:
        print("\nServidor encerrado.")
        return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Prepara ambiente, banco MySQL e inicia o servidor PedeTasty (API + Frontend)."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host do servidor (padrão: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=8000, help="Porta do servidor (padrão: 8000).")
    parser.add_argument(
        "--sem-reload",
        action="store_true",
        help="Desativa o recarregamento automático do Uvicorn.",
    )
    parser.add_argument(
        "--so-setup",
        action="store_true",
        help="Apenas prepara .venv, .env e banco, sem subir o servidor.",
    )
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument(
        "--com-exemplos",
        action="store_true",
        help="Insere cardápio inicial de exemplo se o banco estiver vazio.",
    )
    grupo.add_argument(
        "--sem-exemplos",
        action="store_true",
        help="Não pergunta nem insere dados de exemplo.",
    )
    args = parser.parse_args(argv)

    try:
        python_venv = garantir_venv()
        garantir_dependencias(python_venv)
        garantir_env()
    except (EOFError, KeyboardInterrupt):
        print("\nConfiguração cancelada.")
        return 1
    except subprocess.CalledProcessError as erro:
        print(f"\n[ERRO] Falha ao preparar o ambiente (código {erro.returncode}).")
        return erro.returncode

    if not preparar_banco(
        python_venv,
        com_exemplos=args.com_exemplos,
        sem_exemplos=args.sem_exemplos,
    ):
        print(
            "\nNão foi possível preparar o MySQL. Confira se o servidor MySQL está ativo "
            "e revise o arquivo .env (ou apague-o e rode `python rodar_api.py` novamente)."
        )
        return 1

    if args.so_setup:
        print("\nSetup concluído! Para iniciar depois, execute: python rodar_api.py")
        return 0

    return iniciar_servidor(
        python_venv,
        host=args.host,
        port=args.port,
        reload=not args.sem_reload,
    )


if __name__ == "__main__":
    raise SystemExit(main())

#                                                Developed by: Rodrigo Mateus (Bikila)