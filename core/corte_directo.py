"""Ensayo de corte directo (ASTM D3080 / NTP 339.171).

Se ajusta la envolvente de Mohr–Coulomb:

    τ = c + σn · tan(φ)

donde ``τ`` es el esfuerzo cortante de falla (kg/cm²), ``σn`` el esfuerzo normal
(kg/cm²), ``c`` la cohesión (kg/cm²) y ``φ`` el ángulo de fricción interna.

La cohesión negativa no se recorta silenciosamente: se informa y el resultado
se marca como no válido, porque suele indicar falta de puntos, errores de área
o una envolvente mal definida. Se requieren al menos tres especímenes.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from utils.excepciones import CalculoInvalidoError, DatosInsuficientesError, ValidacionError
from utils.validaciones import validar_longitudes


@dataclass(frozen=True)
class PuntoCorteDirecto:
    """Un espécimen de corte directo."""

    identificacion: str
    esfuerzo_normal_kg_cm2: float
    fuerza_cortante_kg: float
    area_cm2: float
    esfuerzo_cortante_kg_cm2: float


@dataclass(frozen=True)
class ResultadoCorteDirecto:
    """Parámetros de resistencia al corte."""

    puntos: tuple[PuntoCorteDirecto, ...]
    cohesion_kg_cm2: float
    phi_grados: float
    tan_phi: float
    r2: float
    valido: bool
    motivo: str | None = None
    advertencias: tuple[str, ...] = field(default_factory=tuple)


def calcular_corte_directo(
    esfuerzos_normales_kg_cm2: object,
    fuerzas_cortantes_kg: object,
    *,
    areas_cm2: object | None = None,
    area_cm2: object | None = None,
    identificaciones: object | None = None,
    minimo_puntos: int = 3,
) -> ResultadoCorteDirecto:
    """Calcula cohesión y ángulo de fricción por regresión lineal.

    Args:
        esfuerzos_normales_kg_cm2: esfuerzos normales aplicados.
        fuerzas_cortantes_kg: fuerzas cortantes máximas.
        areas_cm2: área de cada espécimen. Si se omite, se usa ``area_cm2``.
        area_cm2: área común para todos los especímenes.
        identificaciones: etiquetas opcionales.
        minimo_puntos: mínimo de especímenes (3 por ASTM D3080).
    """
    sigma = np.asarray(esfuerzos_normales_kg_cm2, dtype=float).ravel()
    fuerzas = np.asarray(fuerzas_cortantes_kg, dtype=float).ravel()
    if areas_cm2 is None:
        if area_cm2 is None:
            raise ValidacionError("Debe indicar el área de la muestra.")
        areas = np.full(sigma.shape, float(area_cm2))
    else:
        areas = np.asarray(areas_cm2, dtype=float).ravel()
    validar_longitudes(sigma, fuerzas, areas, nombres=("σn", "fuerzas", "áreas"))
    if len(sigma) < minimo_puntos:
        raise DatosInsuficientesError(
            f"El corte directo requiere al menos {minimo_puntos} especímenes "
            f"(se recibieron {len(sigma)})."
        )
    if len(sigma) > 50:
        raise ValidacionError("Demasiados especímenes de corte directo (máximo 50).")
    if (
        not np.isfinite(sigma).all()
        or not np.isfinite(fuerzas).all()
        or not np.isfinite(areas).all()
    ):
        raise ValidacionError("Todos los valores deben ser números finitos.")
    if np.any(sigma < 0):
        raise ValidacionError("El esfuerzo normal no puede ser negativo.")
    if np.any(fuerzas < 0):
        raise ValidacionError("La fuerza cortante no puede ser negativa.")
    if np.any(areas <= 0):
        raise ValidacionError("El área de cada espécimen debe ser positiva.")
    if len(set(np.round(sigma, 9))) != len(sigma):
        raise ValidacionError("Los esfuerzos normales deben ser distintos entre especímenes.")

    tau = fuerzas / areas
    if np.any(tau <= 0):
        raise CalculoInvalidoError(
            "El esfuerzo cortante debe ser positivo en todos los especímenes."
        )

    coefs = np.polyfit(sigma, tau, 1)
    tan_phi = float(coefs[0])
    cohesion = float(coefs[1])
    phi = float(np.degrees(np.arctan(tan_phi)))

    tau_ajustado = tan_phi * sigma + cohesion
    ss_res = float(np.sum((tau - tau_ajustado) ** 2))
    ss_tot = float(np.sum((tau - np.mean(tau)) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 1.0

    etiquetas = (
        [str(v) for v in identificaciones]
        if identificaciones is not None
        else [f"E-{i}" for i in range(1, len(sigma) + 1)]
    )
    if len(etiquetas) != len(sigma):
        raise ValidacionError("La cantidad de identificaciones no coincide con los especímenes.")

    puntos = tuple(
        PuntoCorteDirecto(
            identificacion=etiquetas[i].strip() or f"E-{i + 1}",
            esfuerzo_normal_kg_cm2=float(sigma[i]),
            fuerza_cortante_kg=float(fuerzas[i]),
            area_cm2=float(areas[i]),
            esfuerzo_cortante_kg_cm2=float(tau[i]),
        )
        for i in range(len(sigma))
    )

    advertencias: list[str] = []
    motivo = None
    valido = True
    if tan_phi < 0:
        valido = False
        motivo = (
            "La pendiente de la envolvente es negativa (tan φ < 0); "
            "los datos no son físicamente consistentes."
        )
    if cohesion < 0:
        valido = False
        motivo = (
            f"La cohesión calculada es negativa ({cohesion:.3f} kg/cm²). "
            "No se recorta a cero: revise los especímenes y el área usada."
        )
    if phi < 0 or phi > 60:
        advertencias.append(
            f"El ángulo de fricción calculado ({phi:.1f}°) está fuera del rango "
            "habitual 0–60°; verifique los datos."
        )
    if r2 < 0.90:
        advertencias.append(
            f"El ajuste de Mohr–Coulomb tiene R² = {r2:.3f}; la dispersión es alta."
        )

    return ResultadoCorteDirecto(
        puntos=puntos,
        cohesion_kg_cm2=cohesion,
        phi_grados=phi,
        tan_phi=tan_phi,
        r2=r2,
        valido=valido,
        motivo=motivo,
        advertencias=tuple(advertencias),
    )
