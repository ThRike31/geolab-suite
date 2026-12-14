"""Pruebas de densidad de campo por cono de arena (ASTM D1556)."""

from __future__ import annotations

import pytest

from core.densidad_campo import calcular_densidad_campo
from utils.excepciones import CalculoInvalidoError, ValidacionError


def _caso(**kwargs):
    base = {
        "masa_inicial_frasco_arena_g": 6500.0,
        "masa_final_frasco_arena_g": 3200.0,
        "masa_arena_cono_g": 720.0,
        "densidad_arena_g_cm3": 1.42,
        "masa_suelo_humedo_g": 3850.0,
        "humedad_pct": 12.5,
    }
    base.update(kwargs)
    return calcular_densidad_campo(**base)


def test_volumen_y_densidades_calculadas_a_mano() -> None:
    r = _caso()
    masa_hueco = 6500.0 - 3200.0 - 720.0
    volumen = masa_hueco / 1.42
    gamma_humeda = 3850.0 / volumen
    gamma_seca = gamma_humeda / (1.0 + 12.5 / 100.0)
    assert r.masa_arena_hueco_g == pytest.approx(masa_hueco)
    assert r.volumen_hueco_cm3 == pytest.approx(volumen)
    assert r.densidad_humeda_g_cm3 == pytest.approx(gamma_humeda)
    assert r.densidad_seca_g_cm3 == pytest.approx(gamma_seca)


def test_compactacion_relativa_con_mdd() -> None:
    r = _caso(mdd_g_cm3=1.85)
    esperado = (3850.0 / ((6500.0 - 3200.0 - 720.0) / 1.42)) / 1.125 / 1.85 * 100.0
    assert r.compactacion_relativa_pct == pytest.approx(esperado)
    assert r.mdd_g_cm3 == pytest.approx(1.85)
    assert r.cumple_95 is True


def test_sin_mdd_no_calcula_compactacion() -> None:
    r = _caso()
    assert r.compactacion_relativa_pct is None
    assert r.cumple_95 is None
    assert any("No se proporcionó MDD" in a for a in r.advertencias)


def test_compactacion_mayor_al_105_genera_advertencia() -> None:
    r = _caso(mdd_g_cm3=1.70)
    assert r.compactacion_relativa_pct > 105
    assert any("105 %" in a for a in r.advertencias)


def test_compactacion_menor_al_90_genera_advertencia() -> None:
    r = _caso(mdd_g_cm3=2.50)
    assert r.compactacion_relativa_pct < 90
    assert any("90 %" in a for a in r.advertencias)


def test_masa_de_arena_del_hueco_no_positiva() -> None:
    with pytest.raises(CalculoInvalidoError, match="≤ 0"):
        _caso(
            masa_inicial_frasco_arena_g=1000.0,
            masa_final_frasco_arena_g=400.0,
            masa_arena_cono_g=700.0,
        )


def test_masa_final_mayor_que_inicial() -> None:
    with pytest.raises(ValidacionError, match="masa final"):
        _caso(masa_final_frasco_arena_g=7000.0)


def test_densidad_seca_fuera_de_rango_fisico() -> None:
    with pytest.raises(CalculoInvalidoError, match="0.5–3.5"):
        _caso(masa_final_frasco_arena_g=1.0, masa_arena_cono_g=10.0, masa_suelo_humedo_g=1000.0)


def test_humedad_fuera_de_rango() -> None:
    with pytest.raises(ValidacionError):
        _caso(humedad_pct=120.0)


def test_mdd_debe_ser_positiva() -> None:
    with pytest.raises(ValidacionError):
        _caso(mdd_g_cm3=0.0)


def test_ubicacion_se_normaliza() -> None:
    r = _caso(ubicacion="  Calicata C-1  ")
    assert r.ubicacion == "Calicata C-1"
