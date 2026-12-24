"""Pruebas de límites de Atterberg (ASTM D4318).

El límite líquido se genera con una recta de fluidez conocida
``w = -8·log10(N) + 41.2`` para que el valor en 25 golpes sea verificable
analíticamente.
"""

from __future__ import annotations

import math

import pytest

from core.atterberg import (
    calcular_indice_plasticidad,
    calcular_limite_liquido,
    calcular_limite_plastico,
)
from utils.excepciones import DatosInsuficientesError, ValidacionError

PENDIENTE = -8.0
INTERCEPTO = 41.2


def _humedad(golpes: float) -> float:
    return PENDIENTE * math.log10(golpes) + INTERCEPTO


def test_limite_liquido_en_recta_conocida() -> None:
    puntos = [(n, _humedad(n)) for n in (10, 20, 40)]
    r = calcular_limite_liquido(puntos)
    esperado = PENDIENTE * math.log10(25.0) + INTERCEPTO
    assert r.limite_liquido_pct == pytest.approx(esperado)
    assert r.pendiente == pytest.approx(PENDIENTE)
    assert r.intercepto == pytest.approx(INTERCEPTO)
    assert r.r2 == pytest.approx(1.0)
    assert r.n_puntos == 3


def test_limite_liquido_acepta_diccionarios() -> None:
    r = calcular_limite_liquido(
        [
            {"golpes": 10, "humedad": _humedad(10)},
            {"golpes": 20, "humedad": _humedad(20)},
            {"golpes": 40, "humedad": _humedad(40)},
        ]
    )
    assert r.limite_liquido_pct == pytest.approx(PENDIENTE * math.log10(25) + INTERCEPTO)


def test_menos_de_tres_puntos() -> None:
    with pytest.raises(DatosInsuficientesError, match="al menos 3"):
        calcular_limite_liquido([(10, 30.0), (25, 28.0)])


def test_golpes_duplicados() -> None:
    with pytest.raises(ValidacionError, match="duplicados"):
        calcular_limite_liquido([(25, 30.0), (25, 29.0), (30, 28.0)])


@pytest.mark.parametrize("golpes", [0, -5])
def test_golpes_no_positivos(golpes: int) -> None:
    with pytest.raises(ValidacionError, match="> 0"):
        calcular_limite_liquido([(golpes, 30.0), (25, 28.0), (30, 27.0)])


def test_fila_incompleta() -> None:
    with pytest.raises(ValidacionError, match="complete golpes y humedad"):
        calcular_limite_liquido([(10, None), (25, 28.0), (30, 27.0)])


def test_valores_fuera_de_rango_10_40_generan_advertencia() -> None:
    r = calcular_limite_liquido([(5, 34.0), (25, 30.0), (50, 26.0)])
    assert any("10 y 40" in a for a in r.advertencias)


def test_r2_bajo_genera_advertencia() -> None:
    r = calcular_limite_liquido([(10, 40.0), (25, 20.0), (40, 35.0)])
    assert r.pendiente < 0
    assert r.r2 < 0.90
    assert any("R²" in a for a in r.advertencias)


@pytest.mark.parametrize(
    ("puntos", "motivo"),
    [
        ([(10, 40), (25, 40), (30, 40)], "decreciente"),
        ([(10, 10), (25, 20), (30, 30)], "decreciente"),
        ([(10, 40), (15, 38), (20, 36)], "extrapolación"),
        ([(10.5, 40), (25, 38), (30, 36)], "entero"),
    ],
)
def test_curvas_sin_interpolacion_fisica_se_rechazan(puntos, motivo) -> None:
    with pytest.raises(ValidacionError, match=motivo):
        calcular_limite_liquido(puntos)


def test_limite_plastico_promedio_y_desviacion() -> None:
    r = calcular_limite_plastico([17.5, 18.0, 18.5])
    assert r.limite_plastico_pct == pytest.approx(18.0)
    assert r.desviacion_pct == pytest.approx(math.sqrt((0.25 + 0.0 + 0.25) / 3))
    assert r.n_puntos == 3


def test_limite_plastico_requiere_dos_determinaciones() -> None:
    with pytest.raises(DatosInsuficientesError, match="dos determinaciones"):
        calcular_limite_plastico([18.0])


def test_limite_plastico_rechaza_humedad_negativa() -> None:
    with pytest.raises(ValidacionError):
        calcular_limite_plastico([18.0, -1.0])


def test_limite_plastico_con_dispersion_genera_advertencia() -> None:
    r = calcular_limite_plastico([15.0, 20.0])
    assert r.desviacion_pct == pytest.approx(2.5)
    assert any("desviación" in a for a in r.advertencias)


def test_indice_plasticidad() -> None:
    assert calcular_indice_plasticidad(30.0, 18.0) == pytest.approx(12.0)
    assert calcular_indice_plasticidad(30.0, 30.0) == 0.0


def test_indice_plasticidad_negativo_se_rechaza() -> None:
    with pytest.raises(ValidacionError, match="no puede superar"):
        calcular_indice_plasticidad(20.0, 25.0)
