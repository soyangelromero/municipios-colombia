"""Nombres de período con notación ISO 8601 (ver docs/modelo-de-datos.md)."""


def anual(anio: int, ultimo_mes: int = 12) -> str:
    """Año completo ('2025') o acumulado parcial del año ('2026-01/2026-06')."""
    if not 1 <= ultimo_mes <= 12:
        raise ValueError(f"Mes inválido: {ultimo_mes}")
    return str(anio) if ultimo_mes == 12 else en_curso(anio, ultimo_mes)


def en_curso(anio: int, mes: int) -> str:
    """Acumulado de un año sin terminar; en diciembre sigue siendo parcial (2026-01/2026-12)."""
    return f"{anio}-01/{anio}-{mes:02d}"
