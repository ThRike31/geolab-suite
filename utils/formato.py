"""Representación decimal de valores en la interfaz y el informe."""

from decimal import Decimal


def decimal_visible(valor: int | float, decimales: int) -> str:
    """Formatea la representación decimal sin redondear datos del ensayo."""
    return format(Decimal(str(valor)), f".{decimales}f")
