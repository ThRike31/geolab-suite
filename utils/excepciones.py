"""Excepciones específicas de GeoLab Suite.

Se usan para distinguir errores de validación (datos del usuario) de errores
de cálculo o de configuración. Nunca se debe silenciar una excepción que
afecte un resultado científico.
"""

from __future__ import annotations


class GeoLabError(Exception):
    """Error base de la aplicación."""


class ValidacionError(GeoLabError):
    """Los datos de entrada no cumplen las reglas físicas o de formato."""


class DatosInsuficientesError(ValidacionError):
    """No hay suficientes datos para obtener un resultado determinable."""


class CalculoInvalidoError(GeoLabError):
    """El cálculo produjo un resultado físicamente inconsistente."""


class RecursoNoDisponibleError(GeoLabError):
    """Falta un recurso opcional (por ejemplo, una fuente tipográfica)."""
