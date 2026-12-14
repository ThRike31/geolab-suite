"""Validaciones numéricas y de estructura reutilizables.

El motor de cálculo no depende de Streamlit. Estas funciones reciben valores
heterogéneos (por ejemplo, celdas de un ``data_editor``) y los convierten en
números finitos, rechazando NaN, infinitos y textos no numéricos.
"""

from __future__ import annotations

import math
import unicodedata
from collections.abc import Iterable, Sequence
from typing import cast

from utils.excepciones import ValidacionError

#: Límite defensivo para evitar entradas desproporcionadas (DoS lógico).
MAX_FILAS = 500
MAX_TEXTO = 4000


def a_float(
    valor: object,
    nombre: str,
    *,
    permitir_none: bool = False,
) -> float | None:
    """Convierte ``valor`` en un flotante finito.

    Acepta coma decimal (``"1,5"``). Rechaza booleanos, NaN e infinitos.
    """
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        if permitir_none:
            return None
        raise ValidacionError(f"{nombre}: el valor es obligatorio.")

    if isinstance(valor, bool):
        raise ValidacionError(f"{nombre}: se esperaba un número, no un booleano.")

    try:
        texto = str(valor).strip().replace(",", ".") if isinstance(valor, str) else valor
        numero = float(texto)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ValidacionError(f"{nombre}: '{valor}' no es un número válido.") from exc

    if not math.isfinite(numero):
        raise ValidacionError(f"{nombre}: el valor debe ser finito (no NaN ni infinito).")
    return numero


def validar_rango(
    valor: object,
    nombre: str,
    *,
    minimo: float | None = None,
    maximo: float | None = None,
    incluir_minimo: bool = True,
    incluir_maximo: bool = True,
) -> float:
    """Convierte y valida que ``valor`` esté dentro de un intervalo."""
    numero = cast(float, a_float(valor, nombre))
    if minimo is not None and (
        numero < minimo or (not incluir_minimo and math.isclose(numero, minimo))
    ):
        comparador = "≥" if incluir_minimo else ">"
        raise ValidacionError(f"{nombre}: debe ser {comparador} {minimo:g}.")
    if maximo is not None and (
        numero > maximo or (not incluir_maximo and math.isclose(numero, maximo))
    ):
        comparador = "≤" if incluir_maximo else "<"
        raise ValidacionError(f"{nombre}: debe ser {comparador} {maximo:g}.")
    return numero


def validar_positivo(valor: object, nombre: str) -> float:
    """Valida un número estrictamente mayor que cero."""
    return validar_rango(valor, nombre, minimo=0.0, incluir_minimo=False)


def validar_no_negativo(valor: object, nombre: str) -> float:
    """Valida un número mayor o igual que cero."""
    return validar_rango(valor, nombre, minimo=0.0)


def validar_porcentaje(valor: object, nombre: str) -> float:
    """Valida un porcentaje entre 0 y 100 (inclusive)."""
    return validar_rango(valor, nombre, minimo=0.0, maximo=100.0)


def validar_longitudes(
    *secuencias: Sequence[object],
    nombres: Sequence[str] | None = None,
) -> None:
    """Comprueba que todas las secuencias tengan la misma longitud."""
    longitudes = {len(s) for s in secuencias}
    if len(longitudes) > 1:
        etiquetas = nombres or [f"vector {i + 1}" for i in range(len(secuencias))]
        detalle = ", ".join(f"{n}={len(s)}" for n, s in zip(etiquetas, secuencias, strict=True))
        raise ValidacionError(f"Los vectores deben tener la misma longitud ({detalle}).")


def validar_filas(cantidad: int, *, maximo: int = MAX_FILAS) -> None:
    """Limita la cantidad de filas para proteger el servidor."""
    if cantidad > maximo:
        raise ValidacionError(f"Demasiadas filas ({cantidad}); el máximo permitido es {maximo}.")


def validar_suma_porcentajes(
    valores: Iterable[object],
    nombres: Sequence[str],
    *,
    tolerancia: float = 1.5,
) -> None:
    """Valida que una terna de porcentajes sume 100 % dentro de tolerancia."""
    numeros = [a_float(v, n) for v, n in zip(valores, nombres, strict=True)]
    for numero, nombre in zip(numeros, nombres, strict=True):
        validar_porcentaje(numero, nombre)
    suma = sum(n for n in numeros if n is not None)
    if abs(suma - 100.0) > tolerancia:
        raise ValidacionError(
            f"La suma de {', '.join(nombres)} debe ser 100 % (se obtuvo {suma:.2f} %)."
        )


def normalizar_texto(valor: object) -> str:
    """Devuelve texto sin acentos, en minúsculas y sin espacios extremos."""
    texto = unicodedata.normalize("NFKD", str(valor or ""))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return texto.strip().lower()


def redondear(valor: float | None, decimales: int = 2) -> float | None:
    """Redondea de forma segura, preservando ``None``."""
    return None if valor is None else round(float(valor), decimales)
