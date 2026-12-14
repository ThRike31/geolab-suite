"""Límites de Atterberg (ASTM D4318 / NTP 339.129).

Límite líquido
--------------
Se ajusta una recta de fluidez ``w = m · log10(N) + b`` y se evalúa en
``N = 25`` golpes. ASTM D4318 requiere al menos tres determinaciones y
recomienda que los golpes estén comprendidos, aproximadamente, entre 10 y 40.
El software exige tres puntos y advierte si el rango es atípico, pero no
inventa datos faltantes.

Límite plástico
---------------
Es el promedio de al menos dos determinaciones independientes. Si el límite
plástico resulta mayor que el límite líquido, el índice de plasticidad sería
negativo y el cálculo se rechaza.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import mean, pstdev

import numpy as np

from utils.excepciones import DatosInsuficientesError, ValidacionError
from utils.validaciones import a_float, validar_filas, validar_porcentaje


@dataclass(frozen=True)
class ResultadoLimiteLiquido:
    """Resultado del ajuste de la recta de fluidez."""

    limite_liquido_pct: float
    pendiente: float
    intercepto: float
    r2: float
    n_puntos: int
    puntos: tuple[tuple[float, float], ...]
    advertencias: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class ResultadoLimitePlastico:
    """Resultado del límite plástico."""

    limite_plastico_pct: float
    desviacion_pct: float
    n_puntos: int
    advertencias: tuple[str, ...] = field(default_factory=tuple)


def _extraer_par(fila: object, indice: int) -> tuple[float, float]:
    if isinstance(fila, dict):
        golpes = fila.get("golpes", fila.get("N° Golpes"))
        humedad = fila.get("humedad", fila.get("Humedad (%)"))
    else:
        if not isinstance(fila, (list, tuple)) or len(fila) < 2:
            raise ValidacionError(f"Fila {indice}: se esperaban golpes y humedad.")
        golpes, humedad = fila[0], fila[1]
    n = a_float(golpes, f"Fila {indice}: número de golpes", permitir_none=True)
    w = a_float(humedad, f"Fila {indice}: humedad (%)", permitir_none=True)
    if n is None or w is None:
        raise ValidacionError(f"Fila {indice}: complete golpes y humedad.")
    if n <= 0:
        raise ValidacionError(f"Fila {indice}: el número de golpes debe ser > 0.")
    validar_porcentaje(w, f"Fila {indice}: humedad (%)")
    return n, w


def calcular_limite_liquido(
    puntos: list[object],
    *,
    minimo_puntos: int = 3,
) -> ResultadoLimiteLiquido:
    """Calcula el límite líquido por regresión semilogarítmica.

    Args:
        puntos: secuencia de ``(golpes, humedad_pct)`` o diccionarios con
            claves ``golpes`` y ``humedad``.
        minimo_puntos: mínimo de determinaciones (3 por ASTM D4318).

    Raises:
        DatosInsuficientesError: si hay menos de ``minimo_puntos``.
        ValidacionError: si hay golpes duplicados o valores inválidos.
    """
    validar_filas(len(puntos))
    if len(puntos) < minimo_puntos:
        raise DatosInsuficientesError(
            f"El límite líquido requiere al menos {minimo_puntos} determinaciones "
            f"(se recibieron {len(puntos)})."
        )

    pares = [_extraer_par(fila, i) for i, fila in enumerate(puntos, start=1)]
    golpes = [p[0] for p in pares]
    if len(set(golpes)) != len(golpes):
        raise ValidacionError("Hay números de golpes duplicados; use una fila por determinación.")

    advertencias: list[str] = []
    fuera_rango = [n for n in golpes if n < 10 or n > 40]
    if fuera_rango:
        advertencias.append(
            "ASTM D4318 recomienda que las determinaciones estén entre 10 y 40 golpes; "
            f"se encontraron valores fuera de ese intervalo: {', '.join(f'{n:g}' for n in fuera_rango)}."
        )

    x = np.log10(np.asarray(golpes, dtype=float))
    y = np.asarray([p[1] for p in pares], dtype=float)
    pendiente, intercepto = np.polyfit(x, y, 1)
    y_ajustado = pendiente * x + intercepto
    ss_res = float(np.sum((y - y_ajustado) ** 2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 1.0

    limite_liquido = float(pendiente * np.log10(25.0) + intercepto)
    if not np.isfinite(limite_liquido) or not 0.0 <= limite_liquido <= 1000.0:
        raise ValidacionError(
            "El ajuste del límite líquido produjo un valor no físico; revise los datos."
        )
    if r2 < 0.90:
        advertencias.append(
            f"El ajuste de la recta de fluidez tiene R² = {r2:.3f}; la dispersión es alta. "
            "Verifique los puntos experimentales."
        )

    return ResultadoLimiteLiquido(
        limite_liquido_pct=limite_liquido,
        pendiente=float(pendiente),
        intercepto=float(intercepto),
        r2=r2,
        n_puntos=len(pares),
        puntos=tuple(pares),
        advertencias=tuple(advertencias),
    )


def calcular_limite_plastico(valores: list[object]) -> ResultadoLimitePlastico:
    """Calcula el límite plástico como promedio de determinaciones válidas."""
    validar_filas(len(valores))
    if len(valores) < 2:
        raise DatosInsuficientesError(
            "El límite plástico requiere al menos dos determinaciones independientes."
        )
    numeros = [
        validar_porcentaje(v, f"Límite plástico {i}") for i, v in enumerate(valores, start=1)
    ]
    promedio = mean(numeros)
    desviacion = pstdev(numeros) if len(numeros) > 1 else 0.0

    advertencias: list[str] = []
    if desviacion > 1.0:
        advertencias.append(
            f"La desviación estándar del límite plástico es {desviacion:.2f} %; "
            "revise la repetibilidad de las determinaciones."
        )
    return ResultadoLimitePlastico(
        limite_plastico_pct=promedio,
        desviacion_pct=desviacion,
        n_puntos=len(numeros),
        advertencias=tuple(advertencias),
    )


def calcular_indice_plasticidad(ll: float, lp: float) -> float:
    """Calcula ``IP = LL - LP`` y rechaza valores negativos."""
    if lp > ll:
        raise ValidacionError(
            f"El límite plástico ({lp:.1f} %) no puede superar al límite líquido "
            f"({ll:.1f} %). Revise los datos o marque el suelo como no plástico."
        )
    return ll - lp
