"""Pruebas del contenido de humedad (ASTM D2216).

Los valores esperados se calculan de forma independiente con la definición
gravimétrica explícita en cada prueba.
"""

from __future__ import annotations

import math

import pytest

from core.humedad import calcular_especimen, calcular_humedad
from utils.excepciones import ValidacionError


def test_especimen_con_valores_calculados_a_mano() -> None:
    # Recipiente 20 g, húmedo 120 g, seco 100 g:
    # agua = 20 g, sólidos = 80 g, w = 20/80·100 = 25 %.
    r = calcular_especimen("M-1", 20.0, 120.0, 100.0)
    assert r.masa_agua_g == pytest.approx(20.0)
    assert r.masa_solidos_g == pytest.approx(80.0)
    assert r.humedad_pct == pytest.approx(25.0)


def test_promedio_y_desviacion_poblacional() -> None:
    datos = [
        {"id": "A", "mc": 20.0, "mcms": 120.0, "mcds": 100.0},  # 25 %
        {"id": "B", "mc": 20.0, "mcms": 120.0, "mcds": 104.0},  # 16/84 = 19.0476 %
    ]
    r = calcular_humedad(datos)
    w1 = 25.0
    w2 = (120.0 - 104.0) / (104.0 - 20.0) * 100.0
    assert r.n_especimenes == 2
    assert r.promedio_pct == pytest.approx((w1 + w2) / 2)
    assert r.desviacion_pct == pytest.approx(math.sqrt(((w1 - w2) / 2) ** 2))
    assert r.valido is True


def test_un_solo_especimen_tiene_desviacion_cero() -> None:
    r = calcular_humedad([{"id": "A", "mc": 10, "mcms": 60, "mcds": 50}])
    assert r.promedio_pct == pytest.approx(25.0)
    assert r.desviacion_pct == 0.0


def test_identificacion_vacia_usa_etiqueta_por_defecto() -> None:
    r = calcular_especimen("   ", 10.0, 60.0, 50.0)
    assert r.identificacion == "M"


def test_masa_humeda_menor_que_seca_se_rechaza() -> None:
    with pytest.raises(ValidacionError, match="no puede ser menor"):
        calcular_especimen("A", 20.0, 90.0, 100.0)


def test_masa_seca_igual_al_recipiente_se_rechaza() -> None:
    with pytest.raises(ValidacionError, match="mayor que"):
        calcular_especimen("A", 10.0, 10.0, 10.0)


def test_masa_recipiente_negativa_se_rechaza() -> None:
    with pytest.raises(ValidacionError):
        calcular_especimen("A", -1.0, 60.0, 50.0)


def test_lista_vacia_se_rechaza() -> None:
    with pytest.raises(ValidacionError, match="al menos un espécimen"):
        calcular_humedad([])


def test_error_de_fila_indica_el_especimen() -> None:
    datos = [
        {"id": "OK", "mc": 10, "mcms": 60, "mcds": 50},
        {"id": "MAL", "mc": 10, "mcms": 40, "mcds": 50},
    ]
    with pytest.raises(ValidacionError, match="Espécimen 2"):
        calcular_humedad(datos)


def test_advertencia_por_dispersion_mayor_al_20_por_ciento() -> None:
    # 40 % y 20 %: rango relativo = (40-20)/40 = 50 % > 20 %.
    datos = [
        {"id": "A", "mc": 0, "mcms": 140, "mcds": 100},
        {"id": "B", "mc": 0, "mcms": 120, "mcds": 100},
    ]
    r = calcular_humedad(datos)
    assert r.advertencias
    assert any("dispersión" in a for a in r.advertencias)
