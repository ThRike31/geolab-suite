"""Gravedad específica de sólidos (ASTM D854 / NTP 339.131).

Fórmula del picnómetro:

    Gs(T) = Ms / (Ms + M_fw - M_fws)

donde ``Ms`` es la masa de suelo seco, ``M_fw`` la masa del picnómetro con
agua y ``M_fws`` la masa del picnómetro con agua y suelo. La corrección por
temperatura se aplica como:

    Gs(20 °C) = Gs(T) · K(T),   K(T) = ρw(T) / ρw(20 °C)

La densidad del agua se interpola linealmente de una tabla de referencia
entre 4 °C y 40 °C. El resultado se marca como no válido si cae fuera de un
intervalo físicamente plausible (1.5–4.0).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from utils.excepciones import ValidacionError
from utils.validaciones import validar_positivo, validar_rango

FUENTE_DENSIDAD_AGUA = "Tanaka et al. (2001), NISTIR 7383 · GLP 10, ecuación 1"
_TEMP_MIN, _TEMP_MAX = 4, 40


def _densidad_tanaka(t: int) -> float:
    """Densidad de agua pura sin aire, convertida de kg/m³ a g/cm³."""
    fraccion = (t - 3.983035) ** 2 * (t + 301.797) / (522528.9 * (t + 69.34881))
    return 0.999974950 * (1.0 - fraccion)


_DENSIDAD_AGUA = {t: _densidad_tanaka(t) for t in range(_TEMP_MIN, _TEMP_MAX + 1)}


@dataclass(frozen=True)
class ResultadoGravedadEspecifica:
    """Resultado del ensayo de gravedad específica."""

    gs_ensayo: float
    factor_k: float
    gs_20c: float
    temperatura_c: float
    densidad_agua_g_cm3: float
    valido: bool
    advertencias: tuple[str, ...] = field(default_factory=tuple)
    motivo: str | None = None


def densidad_agua_g_cm3(temperatura_c: object) -> float:
    """Densidad del agua (g/cm³) interpolada linealmente entre 4 y 40 °C."""
    temperatura = validar_rango(
        temperatura_c, "Temperatura (°C)", minimo=_TEMP_MIN, maximo=_TEMP_MAX
    )
    nodo_inferior = int(temperatura)
    densidad_inferior = _DENSIDAD_AGUA[nodo_inferior]
    if temperatura == nodo_inferior:
        return densidad_inferior
    return densidad_inferior + (temperatura - nodo_inferior) * (
        _DENSIDAD_AGUA[nodo_inferior + 1] - densidad_inferior
    )


def calcular_gravedad_especifica(
    masa_suelo_seco_g: object,
    masa_picnometro_agua_g: object,
    masa_picnometro_agua_suelo_g: object,
    temperatura_c: object,
) -> ResultadoGravedadEspecifica:
    """Calcula Gs y su corrección a 20 °C."""
    ms = validar_positivo(masa_suelo_seco_g, "Masa de suelo seco (Ms)")
    mfw = validar_positivo(masa_picnometro_agua_g, "Masa picnómetro + agua (Mfw)")
    mfws = validar_positivo(masa_picnometro_agua_suelo_g, "Masa picnómetro + agua + suelo (Mfws)")
    temp = validar_rango(temperatura_c, "Temperatura (°C)", minimo=_TEMP_MIN, maximo=_TEMP_MAX)
    if mfws <= mfw:
        raise ValidacionError(
            "La masa picnómetro + agua + suelo debe ser mayor que la masa picnómetro + agua."
        )

    denominador = ms - (mfws - mfw)
    if denominador <= 0:
        raise ValidacionError(
            "El denominador del cálculo de Gs resultó ≤ 0. Revise las masas del picnómetro."
        )

    gs_ensayo = ms / denominador
    rho = densidad_agua_g_cm3(temp)
    k = rho / _DENSIDAD_AGUA[20]
    gs_20 = gs_ensayo * k

    advertencias: list[str] = []
    motivo = None
    valido = 1.5 < gs_20 < 4.0
    if not valido:
        motivo = (
            f"Control interno: Gs = {gs_20:.3f} está fuera del intervalo abierto 1.5–4.0. "
            "Verifique masas, enrase y temperatura."
        )
    elif not 2.50 <= gs_20 <= 3.00:
        advertencias.append(
            f"Gs = {gs_20:.3f} está fuera del rango típico 2.50–3.00 para suelos minerales; "
            "puede indicar materia orgánica, minerales pesados o un error experimental."
        )

    return ResultadoGravedadEspecifica(
        gs_ensayo=gs_ensayo,
        factor_k=k,
        gs_20c=gs_20,
        temperatura_c=temp,
        densidad_agua_g_cm3=rho,
        valido=valido,
        advertencias=tuple(advertencias),
        motivo=motivo,
    )
