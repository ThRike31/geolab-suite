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

from bisect import bisect_left
from dataclasses import dataclass, field

from utils.excepciones import ValidacionError
from utils.validaciones import validar_positivo

#: Densidad del agua destilada a presión atmosférica (g/cm³).
_DENSIDAD_AGUA: tuple[tuple[int, float], ...] = (
    (4, 0.99997),
    (5, 0.99996),
    (6, 0.99994),
    (7, 0.99990),
    (8, 0.99985),
    (9, 0.99978),
    (10, 0.99970),
    (11, 0.99961),
    (12, 0.99950),
    (13, 0.99938),
    (14, 0.99925),
    (15, 0.99910),
    (16, 0.99894),
    (17, 0.99877),
    (18, 0.99859),
    (19, 0.99840),
    (20, 0.99820),
    (21, 0.99799),
    (22, 0.99777),
    (23, 0.99754),
    (24, 0.99730),
    (25, 0.99704),
    (26, 0.99678),
    (27, 0.99650),
    (28, 0.99622),
    (29, 0.99592),
    (30, 0.99562),
    (31, 0.99531),
    (32, 0.99499),
    (33, 0.99466),
    (34, 0.99432),
    (35, 0.99397),
    (36, 0.99361),
    (37, 0.99324),
    (38, 0.99286),
    (39, 0.99247),
    (40, 0.99207),
)
_TEMPERATURAS = [t for t, _ in _DENSIDAD_AGUA]
_DENSIDADES = [d for _, d in _DENSIDAD_AGUA]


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


def densidad_agua_g_cm3(temperatura_c: float) -> float:
    """Densidad del agua (g/cm³) interpolada linealmente entre 4 y 40 °C."""
    if temperatura_c < _TEMPERATURAS[0] or temperatura_c > _TEMPERATURAS[-1]:
        raise ValidacionError(
            f"La temperatura debe estar entre {_TEMPERATURAS[0]} y {_TEMPERATURAS[-1]} °C."
        )
    posicion = bisect_left(_TEMPERATURAS, temperatura_c)
    if posicion < len(_TEMPERATURAS) and _TEMPERATURAS[posicion] == temperatura_c:
        return _DENSIDADES[posicion]
    inferior = posicion - 1
    superior = posicion
    t0, t1 = _TEMPERATURAS[inferior], _TEMPERATURAS[superior]
    d0, d1 = _DENSIDADES[inferior], _DENSIDADES[superior]
    return d0 + (temperatura_c - t0) * (d1 - d0) / (t1 - t0)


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
    temp = float(validar_positivo(temperatura_c, "Temperatura del ensayo"))
    if not 4.0 <= temp <= 40.0:
        raise ValidacionError("La temperatura del ensayo debe estar entre 4 y 40 °C.")
    if mfws <= mfw:
        raise ValidacionError(
            "La masa picnómetro + agua + suelo debe ser mayor que la masa picnómetro + agua."
        )

    denominador = ms + mfw - mfws
    if denominador <= 0:
        raise ValidacionError(
            "El denominador del cálculo de Gs resultó ≤ 0. Revise las masas del picnómetro."
        )

    gs_ensayo = ms / denominador
    rho = densidad_agua_g_cm3(temp)
    k = rho / 0.99820
    gs_20 = gs_ensayo * k

    advertencias: list[str] = []
    motivo = None
    valido = 1.5 < gs_20 < 4.0
    if not valido:
        motivo = (
            f"Gs = {gs_20:.3f} está fuera del intervalo físicamente plausible 1.5–4.0. "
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
