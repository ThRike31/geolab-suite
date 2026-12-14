"""Pruebas de compresión no confinada (ASTM D2166).

Se usa un espécimen con área inicial exacta de 100 cm² y altura de 100 mm para
que las áreas corregidas y los esfuerzos tengan valores verificables a mano.
"""

from __future__ import annotations

import math

import pytest

from core.compresion import _consistencia, calcular_compresion
from utils.excepciones import CalculoInvalidoError, DatosInsuficientesError, ValidacionError

DIAMETRO = 2.0 * math.sqrt(100.0 / math.pi)  # área = 100 cm²
ALTURA_CM = 10.0  # 100 mm
DELTA = [0.0, 10.0, 20.0, 30.0, 40.0]
CARGAS = [0.0, 100.0 * (1.0 / 0.9), 250.0, 150.0, 100.0]


def test_qu_cu_y_deformacion_de_falla() -> None:
    r = calcular_compresion(DIAMETRO, ALTURA_CM, DELTA, CARGAS)
    # ε = 20 % → A = 100/0.8 = 125 cm²; σ = 250/125 = 2.0 kg/cm².
    assert r.qu_kg_cm2 == pytest.approx(2.0)
    assert r.cu_kg_cm2 == pytest.approx(1.0)
    assert r.deformacion_falla_pct == pytest.approx(20.0)
    assert r.falla_definida is True
    assert r.consistencia == "Muy firme"


def test_puntos_con_area_corregida() -> None:
    r = calcular_compresion(DIAMETRO, ALTURA_CM, DELTA, CARGAS)
    assert r.puntos[0].deformacion_unitaria_pct == pytest.approx(0.0)
    assert r.puntos[2].deformacion_unitaria_pct == pytest.approx(20.0)
    assert r.puntos[2].area_corregida_cm2 == pytest.approx(125.0)
    assert r.puntos[2].esfuerzo_kg_cm2 == pytest.approx(2.0)


def test_sin_caida_posterior_la_falla_no_esta_definida() -> None:
    cargas = [0.0, 200.0, 300.0, 400.0, 500.0]
    r = calcular_compresion(DIAMETRO, ALTURA_CM, DELTA, cargas)
    assert r.falla_definida is False
    assert any("no está claramente definida" in a for a in r.advertencias)


def test_deformacion_mayor_al_15_por_ciento_genera_advertencia() -> None:
    r = calcular_compresion(DIAMETRO, ALTURA_CM, DELTA, CARGAS)
    assert any("15 %" in a for a in r.advertencias)


def test_menos_de_tres_puntos() -> None:
    with pytest.raises(DatosInsuficientesError, match="al menos tres"):
        calcular_compresion(DIAMETRO, ALTURA_CM, DELTA[:2], CARGAS[:2])


def test_deformacion_igual_a_la_altura() -> None:
    with pytest.raises(ValidacionError, match="ε ≥ 100"):
        calcular_compresion(DIAMETRO, ALTURA_CM, [0.0, 50.0, 100.0], [0.0, 10.0, 20.0])


def test_deformacion_decreciente() -> None:
    with pytest.raises(ValidacionError, match="orden"):
        calcular_compresion(DIAMETRO, ALTURA_CM, [0.0, 20.0, 10.0], [0.0, 10.0, 20.0])


def test_deformacion_negativa() -> None:
    with pytest.raises(ValidacionError, match="negativa"):
        calcular_compresion(DIAMETRO, ALTURA_CM, [-1.0, 0.0, 1.0], [0.0, 10.0, 20.0])


def test_cargas_todas_nulas() -> None:
    with pytest.raises(CalculoInvalidoError, match="nulas"):
        calcular_compresion(DIAMETRO, ALTURA_CM, DELTA, [0.0] * len(DELTA))


def test_carga_negativa() -> None:
    with pytest.raises(ValidacionError, match="negativa"):
        calcular_compresion(DIAMETRO, ALTURA_CM, [0.0, 1.0, 2.0], [0.0, -1.0, 2.0])


def test_dimensiones_no_positivas() -> None:
    with pytest.raises(ValidacionError):
        calcular_compresion(0.0, ALTURA_CM, DELTA, CARGAS)
    with pytest.raises(ValidacionError):
        calcular_compresion(DIAMETRO, 0.0, DELTA, CARGAS)


def test_consistencia_muy_blanda() -> None:
    cargas = [0.0, 5.5, 12.5, 7.5, 5.0]
    r = calcular_compresion(DIAMETRO, ALTURA_CM, DELTA, cargas)
    assert r.qu_kg_cm2 == pytest.approx(0.1)
    assert r.consistencia == "Muy blanda"


@pytest.mark.parametrize(
    ("qu", "esperado"),
    [
        (0.10, "Muy blanda"),
        (0.30, "Blanda"),
        (0.70, "Media"),
        (1.50, "Firme"),
        (3.00, "Muy firme"),
        (5.00, "Dura"),
    ],
)
def test_tabla_de_consistencia(qu: float, esperado: str) -> None:
    assert _consistencia(qu) == esperado
