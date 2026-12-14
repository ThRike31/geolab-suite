"""Compactación Proctor (ASTM D698 / D1557, NTP 339.141 / 339.142).

La curva de compactación relaciona la humedad de moldeo con la densidad seca.
Se ajusta una parábola ``γd = a·w² + b·w + c`` y se obtiene:

    OMC = -b / (2a)
    MDD = a·OMC² + b·OMC + c

Reglas de aceptación
--------------------
* Se requieren al menos cuatro puntos con humedades distintas.
* La parábola debe abrir hacia abajo (``a < 0``).
* El vértice debe quedar dentro del intervalo experimental. Si no, el
  resultado se marca como no válido: se trataría de una extrapolación.
* La curva de saturación (ZAV) se usa como cota superior física. Ningún punto
  puede superarla y la MDD tampoco puede superar la ZAV en la OMC.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from utils.excepciones import (
    CalculoInvalidoError,
    DatosInsuficientesError,
    ValidacionError,
)
from utils.validaciones import validar_longitudes, validar_porcentaje, validar_positivo


@dataclass(frozen=True)
class PuntoCompactacion:
    """Punto experimental de la curva de compactación."""

    humedad_pct: float
    densidad_humeda_g_cm3: float
    densidad_seca_g_cm3: float
    zav_g_cm3: float


@dataclass(frozen=True)
class ResultadoProctor:
    """Resultado del ensayo Proctor."""

    puntos: tuple[PuntoCompactacion, ...]
    mdd_g_cm3: float
    omc_pct: float
    coefs: tuple[float, float, float]
    r2: float
    valido: bool
    tipo: str = "Proctor"
    gravedad_especifica: float = 2.65
    densidad_agua_g_cm3: float = 1.0
    motivo: str | None = None
    advertencias: tuple[str, ...] = field(default_factory=tuple)


def densidad_zav(
    humedad_pct: float,
    gravedad_especifica: float,
    *,
    densidad_agua_g_cm3: float = 1.0,
) -> float:
    """Densidad seca de la curva de saturación total (ZAV).

    ``γd_zav = Gs·γw / (1 + Gs·w/100)`` con ``w`` en porcentaje.
    """
    gs = validar_positivo(gravedad_especifica, "Gravedad específica (Gs)")
    w = validar_porcentaje(humedad_pct, "Humedad")
    gamma_w = validar_positivo(densidad_agua_g_cm3, "Densidad del agua")
    return (gs * gamma_w) / (1.0 + gs * w / 100.0)


def calcular_proctor(
    humedades_pct: object,
    densidades_humedas_g_cm3: object,
    *,
    gravedad_especifica: object = 2.65,
    densidad_agua_g_cm3: object = 1.0,
    tipo: str = "Proctor",
    minimo_puntos: int = 4,
    tolerancia_zav_g_cm3: float = 0.005,
) -> ResultadoProctor:
    """Calcula MDD y OMC a partir de los puntos de compactación.

    Args:
        humedades_pct: humedades de moldeo (%).
        densidades_humedas_g_cm3: densidad húmeda de cada molde (g/cm³).
        gravedad_especifica: Gs de los sólidos, usada para la ZAV.
        densidad_agua_g_cm3: densidad del agua (1.0 g/cm³ por defecto).
        tipo: etiqueta del ensayo (Estándar/Modificado).
        minimo_puntos: mínimo de puntos experimentales.
        tolerancia_zav_g_cm3: tolerancia instrumental al comparar con la ZAV.

    Raises:
        DatosInsuficientesError: si hay menos puntos de los exigidos.
        ValidacionError: si los datos no son numéricos o están fuera de rango.
        CalculoInvalidoError: si el ajuste no es físicamente válido.
    """
    w = np.asarray(humedades_pct, dtype=object).ravel()
    gh = np.asarray(densidades_humedas_g_cm3, dtype=object).ravel()
    validar_longitudes(w, gh, nombres=("humedades", "densidades húmedas"))
    if len(w) < max(3, minimo_puntos):
        raise DatosInsuficientesError(
            f"El ensayo Proctor requiere al menos {max(3, minimo_puntos)} puntos "
            f"(se recibieron {len(w)})."
        )
    if len(w) > 200:
        raise ValidacionError("Demasiados puntos para un ensayo Proctor (máximo 200).")

    humedades = [validar_porcentaje(valor, f"Punto {i}: humedad") for i, valor in enumerate(w, 1)]
    densidades_h = [
        validar_positivo(valor, f"Punto {i}: densidad húmeda") for i, valor in enumerate(gh, 1)
    ]
    if len(set(humedades)) != len(humedades):
        raise ValidacionError("Las humedades deben ser distintas para cada punto del Proctor.")

    gs = validar_positivo(gravedad_especifica, "Gravedad específica (Gs)")
    gamma_w = validar_positivo(densidad_agua_g_cm3, "Densidad del agua")
    if not 1.5 < gs < 4.8:
        raise ValidacionError("La gravedad específica Gs debe estar entre 1.5 y 4.8.")

    puntos: list[PuntoCompactacion] = []
    for i, (humedad, gamma_h) in enumerate(zip(humedades, densidades_h, strict=True), start=1):
        gamma_d = gamma_h / (1.0 + humedad / 100.0)
        zav = densidad_zav(humedad, gs, densidad_agua_g_cm3=gamma_w)
        if gamma_d > zav + tolerancia_zav_g_cm3:
            raise ValidacionError(
                f"Punto {i}: la densidad seca {gamma_d:.3f} g/cm³ supera la curva "
                f"de saturación ZAV ({zav:.3f} g/cm³) a w = {humedad:.2f} %. "
                "Revise las masas o el volumen del molde."
            )
        puntos.append(
            PuntoCompactacion(
                humedad_pct=humedad,
                densidad_humeda_g_cm3=gamma_h,
                densidad_seca_g_cm3=gamma_d,
                zav_g_cm3=zav,
            )
        )

    w_arr = np.asarray(humedades, dtype=float)
    gd_arr = np.asarray([p.densidad_seca_g_cm3 for p in puntos], dtype=float)

    coefs = np.polyfit(w_arr, gd_arr, 2)
    a, b, c = (float(coefs[0]), float(coefs[1]), float(coefs[2]))
    if not np.isfinite([a, b, c]).all():
        raise CalculoInvalidoError("El ajuste polinómico produjo coeficientes no finitos.")
    if a >= -1e-9:
        raise CalculoInvalidoError(
            "La parábola ajustada no abre hacia abajo (coeficiente cuadrático ≥ 0); "
            "los datos no describen una curva de compactación válida."
        )

    omc = -b / (2.0 * a)
    mdd = float(np.polyval(coefs, omc))
    if not np.isfinite(omc) or not np.isfinite(mdd):
        raise CalculoInvalidoError("El vértice de la parábola no es finito.")
    if not 0.0 <= omc <= 100.0:
        raise CalculoInvalidoError(f"La OMC calculada ({omc:.2f} %) está fuera de 0–100 %.")
    if mdd <= 0.0:
        raise CalculoInvalidoError("La MDD calculada no es positiva.")

    ajustado = np.polyval(coefs, w_arr)
    ss_res = float(np.sum((gd_arr - ajustado) ** 2))
    ss_tot = float(np.sum((gd_arr - np.mean(gd_arr)) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 1.0

    advertencias: list[str] = []
    motivo = None
    w_min, w_max = float(w_arr.min()), float(w_arr.max())
    dentro_rango = w_min <= omc <= w_max
    if not dentro_rango:
        motivo = (
            f"La OMC ({omc:.2f} %) cae fuera del intervalo experimental "
            f"[{w_min:.2f} %, {w_max:.2f} %]. El resultado sería una extrapolación "
            "y no se acepta como MDD/OMC del ensayo."
        )
    if r2 < 0.90:
        advertencias.append(
            f"El ajuste parabólico tiene R² = {r2:.3f}. La dispersión es alta; "
            "verifique la repetibilidad de los moldes."
        )

    zav_omc = densidad_zav(omc, gs, densidad_agua_g_cm3=gamma_w)
    if mdd > zav_omc + tolerancia_zav_g_cm3:
        raise CalculoInvalidoError(
            f"La MDD ({mdd:.3f} g/cm³) supera la ZAV en la OMC ({zav_omc:.3f} g/cm³). "
            "El resultado es físicamente imposible."
        )

    return ResultadoProctor(
        puntos=tuple(puntos),
        mdd_g_cm3=mdd,
        omc_pct=omc,
        coefs=(a, b, c),
        r2=r2,
        valido=dentro_rango,
        tipo=tipo.strip() or "Proctor",
        gravedad_especifica=gs,
        densidad_agua_g_cm3=gamma_w,
        motivo=motivo,
        advertencias=tuple(advertencias),
    )
