"""Compresión simple no confinada (ASTM D2166 / NTP 339.167).

Esfuerzo corregido por área:

    ε = Δ / H0
    A = A0 / (1 - ε)
    σ = P / A

donde ``Δ`` es la deformación axial (mm), ``H0`` la altura inicial (mm), ``P``
la carga (kg) y ``A`` el área transversal corregida (cm²). La resistencia a la
compresión no confinada ``qu`` es el esfuerzo máximo. Para suelos saturados, la
cohesión no drenada se estima como ``cu = qu/2``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from utils.excepciones import CalculoInvalidoError, DatosInsuficientesError, ValidacionError
from utils.validaciones import validar_longitudes, validar_positivo


@dataclass(frozen=True)
class PuntoCompresion:
    """Punto de la curva esfuerzo–deformación."""

    deformacion_mm: float
    deformacion_unitaria_pct: float
    carga_kg: float
    area_corregida_cm2: float
    esfuerzo_kg_cm2: float


@dataclass(frozen=True)
class ResultadoCompresion:
    """Resultado de compresión no confinada."""

    puntos: tuple[PuntoCompresion, ...]
    qu_kg_cm2: float
    cu_kg_cm2: float
    deformacion_falla_pct: float
    consistencia: str
    falla_definida: bool
    advertencias: tuple[str, ...] = field(default_factory=tuple)


def _consistencia(qu: float) -> str:
    if qu < 0.25:
        return "Muy blanda"
    if qu < 0.50:
        return "Blanda"
    if qu < 1.00:
        return "Media"
    if qu < 2.00:
        return "Firme"
    if qu < 4.00:
        return "Muy firme"
    return "Dura"


def calcular_compresion(
    diametro_cm: object,
    altura_cm: object,
    deformaciones_mm: object,
    cargas_kg: object,
) -> ResultadoCompresion:
    """Calcula ``qu``, ``cu`` y la deformación de falla."""
    diam = validar_positivo(diametro_cm, "Diámetro inicial")
    alt = validar_positivo(altura_cm, "Altura inicial")
    delta = np.asarray(deformaciones_mm, dtype=float).ravel()
    carga = np.asarray(cargas_kg, dtype=float).ravel()
    validar_longitudes(delta, carga, nombres=("deformaciones", "cargas"))
    if len(delta) < 3:
        raise DatosInsuficientesError("La compresión requiere al menos tres puntos.")
    if len(delta) > 500:
        raise ValidacionError("Demasiados puntos de compresión (máximo 500).")
    if not np.isfinite(delta).all() or not np.isfinite(carga).all():
        raise ValidacionError("Deformaciones y cargas deben ser números finitos.")
    if np.any(delta < 0):
        raise ValidacionError("La deformación axial no puede ser negativa.")
    if np.any(carga < 0):
        raise ValidacionError("La carga no puede ser negativa.")
    if np.any(np.diff(delta) < 0):
        raise ValidacionError("Las deformaciones deben registrarse en orden no decreciente.")
    if np.all(carga == 0):
        raise CalculoInvalidoError("Todas las cargas son nulas; no hay curva esfuerzo–deformación.")

    area0 = float(np.pi * (diam / 2.0) ** 2)
    altura_mm = alt * 10.0
    deformacion_unitaria = delta / altura_mm
    if np.any(deformacion_unitaria >= 1.0):
        raise ValidacionError(
            "La deformación axial alcanza o supera la altura inicial (ε ≥ 100 %); "
            "revise las unidades de la deformación."
        )

    areas = area0 / (1.0 - deformacion_unitaria)
    esfuerzos = carga / areas
    if not np.isfinite(esfuerzos).all():
        raise CalculoInvalidoError("La curva de esfuerzo contiene valores no finitos.")
    if np.max(esfuerzos) <= 0:
        raise CalculoInvalidoError("La resistencia máxima calculada no es positiva.")

    idx = int(np.argmax(esfuerzos))
    qu = float(esfuerzos[idx])
    eps_falla = float(deformacion_unitaria[idx] * 100.0)
    cu = qu / 2.0

    advertencias: list[str] = []
    falla_definida = idx < len(esfuerzos) - 1 and float(np.max(esfuerzos[idx + 1 :])) < qu
    if not falla_definida:
        advertencias.append(
            "No se observó una caída posterior al esfuerzo máximo; la falla no está "
            "claramente definida. Se reporta el máximo como qu, pero debe verificarse "
            "si el ensayo terminó antes de la falla."
        )
    if eps_falla > 15.0:
        advertencias.append(
            f"La deformación en el máximo es {eps_falla:.1f} %, superior al 15 % "
            "habitual para definir falla; revise el ensayo."
        )

    puntos = tuple(
        PuntoCompresion(
            deformacion_mm=float(delta[i]),
            deformacion_unitaria_pct=float(deformacion_unitaria[i] * 100.0),
            carga_kg=float(carga[i]),
            area_corregida_cm2=float(areas[i]),
            esfuerzo_kg_cm2=float(esfuerzos[i]),
        )
        for i in range(len(delta))
    )

    return ResultadoCompresion(
        puntos=puntos,
        qu_kg_cm2=qu,
        cu_kg_cm2=cu,
        deformacion_falla_pct=eps_falla,
        consistencia=_consistencia(qu),
        falla_definida=falla_definida,
        advertencias=tuple(advertencias),
    )
