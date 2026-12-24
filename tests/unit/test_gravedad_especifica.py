"""Pruebas de gravedad específica de sólidos (ASTM D854)."""

from __future__ import annotations

import pytest

from core.gravedad_especifica import (
    calcular_gravedad_especifica,
    densidad_agua_g_cm3,
)
from utils.excepciones import ValidacionError


def test_gs_a_20_c_calculada_a_mano() -> None:
    # Gs = 50 / (50 + 650 − 681) = 50 / 19.
    r = calcular_gravedad_especifica(50.0, 650.0, 681.0, 20.0)
    assert r.gs_ensayo == pytest.approx(50.0 / 19.0)
    assert r.factor_k == pytest.approx(1.0)
    assert r.gs_20c == pytest.approx(50.0 / 19.0)
    assert r.densidad_agua_g_cm3 == pytest.approx(0.99820675, abs=1e-8)
    assert r.valido is True
    assert r.motivo is None


def test_correccion_por_temperatura_a_4_c() -> None:
    r = calcular_gravedad_especifica(50.0, 650.0, 681.0, 4.0)
    k = 0.9999749 / 0.9982067
    assert r.factor_k == pytest.approx(k)
    assert r.gs_20c == pytest.approx((50.0 / 19.0) * k)


def test_densidad_del_agua_en_puntos_tabulares() -> None:
    assert densidad_agua_g_cm3(20) == pytest.approx(0.99820675, abs=1e-8)
    assert densidad_agua_g_cm3(25) == pytest.approx(0.99704702, abs=1e-8)
    assert densidad_agua_g_cm3(4) == pytest.approx(0.9999749, abs=1e-7)
    assert densidad_agua_g_cm3(40) == pytest.approx(0.9922152, abs=1e-7)


def test_densidad_del_agua_interpolada() -> None:
    # Punto medio de las densidades a 22 °C y 23 °C de Tanaka et al., tabla 1.
    assert densidad_agua_g_cm3(22.5) == pytest.approx((0.9977730 + 0.9975408) / 2, abs=1e-7)


@pytest.mark.parametrize("temperatura", [3.9, 40.1, -5, 100, float("nan")])
def test_temperatura_fuera_de_tabla(temperatura: float) -> None:
    with pytest.raises(ValidacionError):
        densidad_agua_g_cm3(temperatura)
    with pytest.raises(ValidacionError):
        calcular_gravedad_especifica(50.0, 650.0, 681.0, temperatura)


def test_masa_picnometro_con_suelo_no_mayor_que_sin_suelo() -> None:
    with pytest.raises(ValidacionError, match="mayor que"):
        calcular_gravedad_especifica(50.0, 650.0, 650.0, 20.0)


def test_denominador_no_positivo() -> None:
    with pytest.raises(ValidacionError, match="denominador"):
        calcular_gravedad_especifica(10.0, 650.0, 660.0, 20.0)


def test_gs_imposible_se_marca_invalida() -> None:
    # Gs = 1.2, por debajo de 1.5: el resultado no es válido.
    r = calcular_gravedad_especifica(50.0, 650.0, 658.3333333333, 20.0)
    assert r.valido is False
    assert r.motivo is not None
    assert "1.5–4.0" in r.motivo


def test_gs_fuera_del_rango_tipico_genera_advertencia() -> None:
    # Gs = 2.0 está dentro de 1.5–4.0 pero fuera de 2.50–3.00.
    r = calcular_gravedad_especifica(50.0, 650.0, 675.0, 20.0)
    assert r.valido is True
    assert r.gs_20c == pytest.approx(2.0)
    assert r.advertencias
    assert any("2.50–3.00" in a for a in r.advertencias)


def test_masas_deben_ser_positivas() -> None:
    with pytest.raises(ValidacionError):
        calcular_gravedad_especifica(0.0, 650.0, 681.0, 20.0)
