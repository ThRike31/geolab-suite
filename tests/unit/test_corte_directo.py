"""Pruebas del corte directo (ASTM D3080).

La envolvente sintética es ``τ = 0.20 + σ·tan(30°)`` expresada en kg/cm².
"""

from __future__ import annotations

import math

import pytest

from core.corte_directo import calcular_corte_directo
from utils.excepciones import CalculoInvalidoError, DatosInsuficientesError, ValidacionError

SIGMA = [0.5, 1.0, 1.5, 2.0]
TAN_30 = math.tan(math.radians(30.0))
COHESION = 0.2
TAU = [COHESION + s * TAN_30 for s in SIGMA]
AREA = 100.0
FUERZAS = [t * AREA for t in TAU]


def test_parametros_de_envolvente_conocida() -> None:
    r = calcular_corte_directo(SIGMA, FUERZAS, area_cm2=AREA)
    assert r.valido is True
    assert r.cohesion_kg_cm2 == pytest.approx(COHESION)
    assert r.tan_phi == pytest.approx(TAN_30)
    assert r.phi_grados == pytest.approx(30.0)
    assert r.r2 == pytest.approx(1.0)
    assert len(r.puntos) == 4


def test_puntos_conservan_area_y_esfuerzo() -> None:
    r = calcular_corte_directo(SIGMA, FUERZAS, area_cm2=AREA, identificaciones=list("ABCD"))
    primero = r.puntos[0]
    assert primero.identificacion == "A"
    assert primero.esfuerzo_normal_kg_cm2 == pytest.approx(0.5)
    assert primero.fuerza_cortante_kg == pytest.approx(TAU[0] * AREA)
    assert primero.area_cm2 == pytest.approx(AREA)
    assert primero.esfuerzo_cortante_kg_cm2 == pytest.approx(TAU[0])


def test_areas_individuales() -> None:
    areas = [50.0, 100.0, 200.0, 100.0]
    fuerzas = [TAU[i] * areas[i] for i in range(4)]
    r = calcular_corte_directo(SIGMA, fuerzas, areas_cm2=areas)
    assert r.cohesion_kg_cm2 == pytest.approx(COHESION)
    assert r.phi_grados == pytest.approx(30.0)


def test_cohesion_negativa_no_se_recorta() -> None:
    # Recta ajustada: τ = 0.15·σ − 0.0667 → cohesión negativa.
    r = calcular_corte_directo([1.0, 2.0, 3.0], [0.1, 0.2, 0.4], area_cm2=1.0)
    assert r.cohesion_kg_cm2 == pytest.approx(-0.0666666667)
    assert r.valido is False
    assert "negativa" in (r.motivo or "")


def test_pendiente_negativa_invalida() -> None:
    r = calcular_corte_directo([1.0, 2.0, 3.0], [1.0, 0.8, 0.6], area_cm2=1.0)
    assert r.tan_phi < 0
    assert r.valido is False
    assert "pendiente" in (r.motivo or "")


def test_menos_de_tres_especimenes() -> None:
    with pytest.raises(DatosInsuficientesError, match="al menos 3"):
        calcular_corte_directo(SIGMA[:2], FUERZAS[:2], area_cm2=AREA)


def test_esfuerzos_normales_duplicados() -> None:
    with pytest.raises(ValidacionError, match="distintos"):
        calcular_corte_directo([1.0, 1.0, 2.0], [1.0, 1.0, 2.0], area_cm2=1.0)


def test_area_no_positiva() -> None:
    with pytest.raises(ValidacionError, match="área"):
        calcular_corte_directo(SIGMA, FUERZAS, area_cm2=0.0)


def test_area_individual_no_positiva() -> None:
    with pytest.raises(ValidacionError, match="área"):
        calcular_corte_directo([1, 2, 3], [1, 2, 3], areas_cm2=[1.0, 0.0, 1.0])


def test_fuerza_negativa() -> None:
    with pytest.raises(ValidacionError, match="fuerza"):
        calcular_corte_directo([1, 2, 3], [1.0, -1.0, 3.0], area_cm2=1.0)


def test_fuerza_nula_produce_esfuerzo_no_positivo() -> None:
    with pytest.raises(CalculoInvalidoError, match="positivo"):
        calcular_corte_directo([1, 2, 3], [1.0, 0.0, 3.0], area_cm2=1.0)


def test_falta_area() -> None:
    with pytest.raises(ValidacionError, match="área"):
        calcular_corte_directo(SIGMA, FUERZAS)


def test_identificaciones_desalineadas() -> None:
    with pytest.raises(ValidacionError, match="identificaciones"):
        calcular_corte_directo(SIGMA, FUERZAS, area_cm2=AREA, identificaciones=["A", "B"])


def test_identificaciones_vacias_usan_defecto() -> None:
    r = calcular_corte_directo(SIGMA, FUERZAS, area_cm2=AREA, identificaciones=["", "B", "C", "D"])
    assert r.puntos[0].identificacion == "E-1"


def test_dispersion_alta_genera_advertencia() -> None:
    r = calcular_corte_directo([1.0, 2.0, 3.0], [0.5, 1.0, 0.6], area_cm2=1.0)
    assert r.r2 < 0.90
    assert any("R²" in a for a in r.advertencias)
