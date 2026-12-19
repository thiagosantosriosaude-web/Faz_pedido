from cli.aplicacao import Aplicacao


if __name__ == "__main__":
    try:
        Aplicacao(carregar_exemplos=True).iniciar()
    except (EOFError, KeyboardInterrupt):
        print("\nPrograma encerrado.")
