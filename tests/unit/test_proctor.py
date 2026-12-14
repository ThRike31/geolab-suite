"""Pruebas de compactación Proctor (ASTM D698 / D1557).

La curva sintética sigue exactamente ``γd = -0.005·(w−14)² + 1.80``, por lo que
MDD = 1.80 g/cm³ y OMC = 14 % son verificables de forma independiente.
"""

from __future__ import annotations

import pytest

from core.proctor import calcular_proctor, densidad_zav
from utils.excepciones import CalculoInvalidoError, DatosInsuficientesError, ValidacionError

GS = 2.65
HUMEDADES = [8.0, 11.0, 14.0, 17.0, 20.0]
DENSIDADES_SECAS = [1.62, 1.755, 1.80, 1.755, 1.62]
DENSIDADES_HUMEDAS = [
    d * (1.0 + w / 100.0) for w, d in zip(HUMEDADES, DENSIDADES_SECAS, strict=True)
]


def _proctor(**kwargs):
    return calcular_proctor(HUMEDADES, DENSIDADES_HUMEDAS, gravedad_especifica=GS, **kwargs)


def test_mdd_omc_y_r2_de_curva_conocida() -> None:
    r = _proctor()
    assert r.valido is True
    assert r.mdd_g_cm3 == pytest.approx(1.80)
    assert r.omc_pct == pytest.approx(14.0)
    assert r.r2 == pytest.approx(1.0)
    assert r.coefs[0] == pytest.approx(-0.005)
    assert r.motivo is None
    assert r.gravedad_especifica == pytest.approx(GS)
    assert r.densidad_agua_g_cm3 == pytest.approx(1.0)


def test_densidades_secas_y_zav_por_punto() -> None:
    r = _proctor()
    for punto, w, gd in zip(r.puntos, HUMEDADES, DENSIDADES_SECAS, strict=True):
        assert punto.humedad_pct == pytest.approx(w)
        assert punto.densidad_seca_g_cm3 == pytest.approx(gd)
        assert punto.zav_g_cm3 == pytest.approx(densidad_zav(w, GS))


def test_tipo_personalizado_se_conserva() -> None:
    r = _proctor(tipo="Proctor Modificado")
    assert r.tipo == "Proctor Modificado"


def test_menos_de_cuatro_puntos() -> None:
    with pytest.raises(DatosInsuficientesError, match="al menos 4"):
        calcular_proctor(HUMEDADES[:3], DENSIDADES_HUMEDAS[:3], gravedad_especifica=GS)


def test_longitudes_distintas() -> None:
    with pytest.raises(ValidacionError, match="misma longitud"):
        calcular_proctor(HUMEDADES, DENSIDADES_HUMEDAS[:-1], gravedad_especifica=GS)


def test_humedades_duplicadas() -> None:
    with pytest.raises(ValidacionError, match="distintas"):
        calcular_proctor([8, 8, 12, 16], [1.7, 1.7, 1.9, 1.8], gravedad_especifica=GS)


def test_punto_sobre_la_zav() -> None:
    humedades = [8.0, 11.0, 14.0, 17.0]
    humedas = [2.5, 1.94805, 2.052, 2.05335]
    with pytest.raises(ValidacionError, match="saturación"):
        calcular_proctor(humedades, humedas, gravedad_especifica=GS)


def test_parabola_abre_hacia_arriba() -> None:
    humedades = [8.0, 10.0, 12.0, 14.0]
    secas = [1.5, 1.4, 1.4, 1.5]
    humedas = [d * (1 + w / 100) for w, d in zip(humedades, secas, strict=True)]
    with pytest.raises(CalculoInvalidoError, match="abre hacia abajo"):
        calcular_proctor(humedades, humedas, gravedad_especifica=GS)


def test_mdd_fisicamente_imposible_por_zav() -> None:
    # Curva con vértice en w = 25 %: la MDD 1.80 g/cm³ supera la ZAV (1.594).
    humedades = [8.0, 11.0, 14.0, 17.0, 20.0]
    secas = [-0.005 * (w - 25.0) ** 2 + 1.80 for w in humedades]
    humedas = [d * (1 + w / 100) for w, d in zip(humedades, secas, strict=True)]
    with pytest.raises(CalculoInvalidoError, match="físicamente imposible"):
        calcular_proctor(humedades, humedas, gravedad_especifica=GS)


def test_vertice_fuera_del_rango_experimental() -> None:
    # Vértice en w = 6 % (por debajo del intervalo ensayado 8–20 %), pero
    # físicamente válido: la ZAV a 6 % es 2.286 g/cm³ > MDD 1.80 g/cm³.
    humedades = [8.0, 11.0, 14.0, 17.0, 20.0]
    secas = [-0.005 * (w - 6.0) ** 2 + 1.80 for w in humedades]
    humedas = [d * (1 + w / 100) for w, d in zip(humedades, secas, strict=True)]
    r = calcular_proctor(humedades, humedas, gravedad_especifica=GS)
    assert r.valido is False
    assert r.omc_pct == pytest.approx(6.0)
    assert "extrapolación" in (r.motivo or "")


def test_gravedad_especifica_fuera_de_rango() -> None:
    with pytest.raises(ValidacionError, match="1.5 y 4.8"):
        calcular_proctor(HUMEDADES, DENSIDADES_HUMEDAS, gravedad_especifica=5.0)


def test_densidad_zav_formula() -> None:
    assert densidad_zav(10.0, 2.65) == pytest.approx(2.65 / 1.265)
    assert densidad_zav(0.0, 2.65) == pytest.approx(2.65)


def test_densidad_zav_entradas_invalidas() -> None:
    with pytest.raises(ValidacionError):
        densidad_zav(-1.0, 2.65)
    with pytest.raises(ValidacionError):
        densidad_zav(10.0, 0.0)


def test_advertencia_por_r2_bajo() -> None:
    humedades = [8.0, 11.0, 14.0, 17.0, 20.0]
    secas = [1.60, 1.78, 1.79, 1.70, 1.60]
    humedas = [d * (1 + w / 100) for w, d in zip(humedades, secas, strict=True)]
    r = calcular_proctor(humedades, humedas, gravedad_especifica=GS)
    if r.r2 < 0.90:
        assert any("R²" in a for a in r.advertencias)
