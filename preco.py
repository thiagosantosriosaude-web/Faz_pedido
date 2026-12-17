from decimal import Decimal, InvalidOperation


def validar_preco(novo_preco):
    try:
        preco = Decimal(str(novo_preco))
    except (InvalidOperation, ValueError):
        raise ValueError("O preço deve ser um número válido")
    if not preco.is_finite() or preco < 0:
        raise ValueError("O preço deve ser um número válido e não negativo")
    if preco.as_tuple().exponent < -2:
        raise ValueError("O preço deve ter no máximo duas casas decimais")
    return preco
