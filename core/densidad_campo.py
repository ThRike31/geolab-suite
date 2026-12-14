"""Densidad de campo por el método del cono de arena (ASTM D1556 / NTP 339.143).

    V_hueco = (M_inicial - M_final - M_cono) / γ_arena
    γ_húmeda = M_suelo_húmedo / V_hueco
    γ_seca = γ_húmeda / (1 + w/100)

La compactación relativa solo se calcula si se dispone de una MDD de laboratorio
y se reporta como referencia; no implica por sí sola aceptación normativa.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from utils.excepciones import CalculoInvalidoError, ValidacionError
from utils.validaciones import validar_porcentaje, validar_positivo


@dataclass(frozen=True)
class ResultadoDensidadCampo:
    """Resultado del ensayo de densidad de campo."""

    ubicacion: str
    masa_arena_hueco_g: float
    volumen_hueco_cm3: float
    densidad_humeda_g_cm3: float
    densidad_seca_g_cm3: float
    humedad_pct: float
    compactacion_relativa_pct: float | None
    mdd_g_cm3: float | None
    cumple_95: bool | None
    advertencias: tuple[str, ...] = field(default_factory=tuple)


def calcular_densidad_campo(
    masa_inicial_frasco_arena_g: object,
    masa_final_frasco_arena_g: object,
    masa_arena_cono_g: object,
    densidad_arena_g_cm3: object,
    masa_suelo_humedo_g: object,
    humedad_pct: object,
    *,
    mdd_g_cm3: object | None = None,
    ubicacion: str = "",
) -> ResultadoDensidadCampo:
    """Calcula densidades húmeda/seca y compactación relativa opcional."""
    m_ini = validar_positivo(masa_inicial_frasco_arena_g, "Masa inicial frasco + arena")
    m_fin = validar_positivo(masa_final_frasco_arena_g, "Masa final frasco + arena")
    m_cono = validar_positivo(masa_arena_cono_g, "Masa de arena en el cono")
    gamma_arena = validar_positivo(densidad_arena_g_cm3, "Densidad de la arena calibrada")
    masa_suelo = validar_positivo(masa_suelo_humedo_g, "Masa de suelo húmedo extraído")
    humedad = validar_porcentaje(humedad_pct, "Humedad de campo")

    if m_fin > m_ini:
        raise ValidacionError("La masa final no puede superar la masa inicial del frasco.")

    masa_hueco = m_ini - m_fin - m_cono
    if masa_hueco <= 0:
        raise CalculoInvalidoError(
            f"La masa de arena del hueco es {masa_hueco:.2f} g (≤ 0). "
            "Revise las masas del frasco y del cono."
        )

    volumen = masa_hueco / gamma_arena
    if volumen <= 0:
        raise CalculoInvalidoError("El volumen del hueco no es positivo.")
    gamma_humeda = masa_suelo / volumen
    gamma_seca = gamma_humeda / (1.0 + humedad / 100.0)

    if not 0.5 <= gamma_seca <= 3.5:
        raise CalculoInvalidoError(
            f"La densidad seca de campo ({gamma_seca:.3f} g/cm³) está fuera del "
            "intervalo físicamente plausible 0.5–3.5 g/cm³."
        )

    compactacion = None
    cumple_95 = None
    mdd = None
    advertencias: list[str] = []
    if mdd_g_cm3 is not None:
        mdd = validar_positivo(mdd_g_cm3, "MDD del Proctor")
        compactacion = gamma_seca / mdd * 100.0
        cumple_95 = compactacion >= 95.0
        if compactacion > 105.0:
            advertencias.append(
                f"La compactación relativa ({compactacion:.1f} %) supera 105 %; "
                "verifique la MDD de referencia, la humedad y la calibración de la arena."
            )
        elif compactacion < 90.0:
            advertencias.append(
                f"La compactación relativa ({compactacion:.1f} %) es inferior a 90 %."
            )
    else:
        advertencias.append(
            "No se proporcionó MDD; solo se reportan densidades, sin compactación relativa."
        )

    return ResultadoDensidadCampo(
        ubicacion=(ubicacion or "").strip(),
        masa_arena_hueco_g=masa_hueco,
        volumen_hueco_cm3=volumen,
        densidad_humeda_g_cm3=gamma_humeda,
        densidad_seca_g_cm3=gamma_seca,
        humedad_pct=humedad,
        compactacion_relativa_pct=compactacion,
        mdd_g_cm3=mdd,
        cumple_95=cumple_95,
        advertencias=tuple(advertencias),
    )
