"""Pruebas del ensayo CBR (ASTM D1883)."""

from __future__ import annotations

import pytest

from core.cbr import (
    CARGA_PATRON_01_LB,
    CARGA_PATRON_02_LB,
    calcular_cbr,
    calcular_molde_cbr,
    estimar_cbr_95_mdd,
)
from utils.excepciones import CalculoInvalidoError, DatosInsuficientesError, ValidacionError

P_LINEAL = [0.0, 0.05, 0.10, 0.15, 0.20, 0.30]
Q_LINEAL = [0.0, 100.0, 200.0, 300.0, 400.0, 600.0]


def test_cbr_curva_lineal() -> None:
    r = calcular_molde_cbr(P_LINEAL, Q_LINEAL, golpes=56)
    assert r.origen_corregido is False
    assert r.carga_01_lb == pytest.approx(200.0)
    assert r.carga_02_lb == pytest.approx(400.0)
    assert r.cbr_01_pct == pytest.approx(200.0 / CARGA_PATRON_01_LB * 100.0)
    assert r.cbr_02_pct == pytest.approx(400.0 / CARGA_PATRON_02_LB * 100.0)
    assert r.cbr_diseno_pct == pytest.approx(r.cbr_02_pct)
    assert r.golpes == 56


def test_correccion_de_origen_concava() -> None:
    p = [0.0, 0.05, 0.10, 0.15, 0.20, 0.30]
    q = [0.0, 50.0, 150.0, 300.0, 450.0, 650.0]
    r = calcular_molde_cbr(p, q, golpes=25)
    assert r.origen_corregido is True
    assert r.desplazamiento_origen_pulg == pytest.approx(0.025)
    # Penetración corregida: 0.1 y 0.2 interpoladas sobre p − 0.025.
    assert r.carga_01_lb == pytest.approx(225.0)
    assert r.carga_02_lb == pytest.approx(500.0)
    assert r.cbr_01_pct == pytest.approx(225.0 / 3000.0 * 100.0)
    assert r.cbr_02_pct == pytest.approx(500.0 / 4500.0 * 100.0)
    assert any("corrección de origen" in a for a in r.advertencias)


def test_correccion_de_origen_puede_desactivarse() -> None:
    p = [0.0, 0.05, 0.10, 0.15, 0.20, 0.30]
    q = [0.0, 50.0, 150.0, 300.0, 450.0, 650.0]
    r = calcular_molde_cbr(p, q, golpes=25, aplicar_correccion_origen=False)
    assert r.origen_corregido is False
    assert r.carga_01_lb == pytest.approx(150.0)
    assert r.carga_02_lb == pytest.approx(450.0)


def test_adopta_el_cbr_de_0_2_si_es_mayor() -> None:
    p = P_LINEAL
    q = [0.0, 150.0, 300.0, 350.0, 400.0, 600.0]
    r = calcular_molde_cbr(p, q, golpes=10)
    assert r.cbr_01_pct == pytest.approx(10.0)
    assert r.cbr_02_pct == pytest.approx(400.0 / 4500.0 * 100.0)
    assert r.cbr_diseno_pct == pytest.approx(r.cbr_01_pct)


def test_advertencia_por_cbr_mayor_a_100() -> None:
    q = [0.0, 1000.0, 2000.0, 3000.0, 5000.0, 6000.0]
    r = calcular_molde_cbr(P_LINEAL, q, golpes=56)
    assert r.cbr_diseno_pct > 100.0
    assert any("supera 100" in a for a in r.advertencias)


def test_curva_debe_cubrir_0_1_y_0_2() -> None:
    with pytest.raises(DatosInsuficientesError, match="0.1"):
        calcular_molde_cbr([0.0, 0.05, 0.1], [0.0, 100.0, 200.0], golpes=10)


def test_curva_con_menos_de_tres_puntos() -> None:
    with pytest.raises(DatosInsuficientesError, match="tres puntos"):
        calcular_molde_cbr([0.0, 0.2], [0.0, 400.0], golpes=10)


def test_penetraciones_no_crecientes() -> None:
    with pytest.raises(ValidacionError, match="crecientes"):
        calcular_molde_cbr([0.0, 0.1, 0.1, 0.2], [0.0, 100.0, 200.0, 300.0], golpes=10)


def test_carga_negativa() -> None:
    with pytest.raises(ValidacionError, match="negativa"):
        calcular_molde_cbr([0.0, 0.1, 0.2], [0.0, -10.0, 300.0], golpes=10)


def test_penetracion_negativa() -> None:
    with pytest.raises(ValidacionError, match="negativa"):
        calcular_molde_cbr([-0.1, 0.1, 0.2], [0.0, 100.0, 300.0], golpes=10)


def test_carga_totalmente_nula() -> None:
    with pytest.raises(CalculoInvalidoError, match="nula"):
        calcular_molde_cbr([0.0, 0.1, 0.2], [0.0, 0.0, 0.0], golpes=10)


def test_golpes_no_positivos() -> None:
    with pytest.raises(ValidacionError, match="golpes"):
        calcular_molde_cbr(P_LINEAL, Q_LINEAL, golpes=0)


def test_tres_puntos_suficientes() -> None:
    r = calcular_molde_cbr([0.0, 0.1, 0.2], [0.0, 200.0, 400.0], golpes=10)
    assert r.cbr_01_pct == pytest.approx(200.0 / 3000.0 * 100.0)


def test_varios_moldes_se_ordenan_de_mayor_a_menor() -> None:
    moldes = {
        10: (P_LINEAL, Q_LINEAL),
        56: (P_LINEAL, Q_LINEAL),
        25: (P_LINEAL, Q_LINEAL),
    }
    r = calcular_cbr(moldes, densidades_secas_g_cm3={56: 1.95, 25: 1.88, 10: 1.80})
    assert [m.golpes for m in r] == [56, 25, 10]
    assert r[0].densidad_seca_g_cm3 == pytest.approx(1.95)


def test_cbr_sin_moldes() -> None:
    with pytest.raises(DatosInsuficientesError, match="al menos un molde"):
        calcular_cbr({})


def test_cbr_demasiados_moldes() -> None:
    moldes = dict.fromkeys(range(1, 12), (P_LINEAL, Q_LINEAL))
    with pytest.raises(ValidacionError, match="máximo 10"):
        calcular_cbr(moldes)


def test_error_en_molde_indica_golpes() -> None:
    with pytest.raises(ValidacionError, match="Molde de 25 golpes"):
        calcular_cbr({25: ([0.0, 0.05, 0.1], [0.0, 1.0, 2.0])})


def test_densidad_seca_debe_ser_positiva() -> None:
    with pytest.raises(ValidacionError, match="densidad seca"):
        calcular_cbr({56: (P_LINEAL, Q_LINEAL)}, densidades_secas_g_cm3={56: 0.0})


def _resultado(golpes: int, densidad: float, q: list[float]):
    return calcular_molde_cbr(P_LINEAL, q, golpes=golpes, densidad_seca_g_cm3=densidad)


def test_estimacion_cbr_95_mdd_por_interpolacion() -> None:
    r1 = _resultado(10, 1.7, [0.0, 50.0, 100.0, 150.0, 200.0, 300.0])  # diseño 4.444 %
    r2 = _resultado(56, 1.9, Q_LINEAL)  # diseño 8.889 %
    est = estimar_cbr_95_mdd((r1, r2), mdd_g_cm3=2.0)
    # 95 % de 2.0 = 1.9 → extremo superior ensayado.
    assert est.determinada is True
    assert est.densidad_objetivo_g_cm3 == pytest.approx(1.9)
    assert est.cbr_pct == pytest.approx(r2.cbr_diseno_pct)


def test_estimacion_en_punto_intermedio() -> None:
    r1 = _resultado(10, 1.7, [0.0, 50.0, 100.0, 150.0, 200.0, 300.0])
    r2 = _resultado(56, 1.9, Q_LINEAL)
    est = estimar_cbr_95_mdd((r1, r2), mdd_g_cm3=1.9)
    # 0.95·1.9 = 1.805 → interpolación lineal entre 4.444 y 8.889.
    cbr_1 = r1.cbr_diseno_pct
    cbr_2 = r2.cbr_diseno_pct
    esperado = cbr_1 + (1.805 - 1.7) / (1.9 - 1.7) * (cbr_2 - cbr_1)
    assert est.cbr_pct == pytest.approx(esperado)


def test_estimacion_fuera_del_intervalo_no_extrapola() -> None:
    r1 = _resultado(10, 1.7, [0.0, 50.0, 100.0, 150.0, 200.0, 300.0])
    r2 = _resultado(56, 1.9, Q_LINEAL)
    est = estimar_cbr_95_mdd((r1, r2), mdd_g_cm3=2.2)
    assert est.determinada is False
    assert "No se extrapola" in (est.motivo or "")


def test_estimacion_requiere_dos_densidades() -> None:
    r1 = _resultado(10, 1.7, Q_LINEAL)
    est = estimar_cbr_95_mdd((r1,), mdd_g_cm3=2.0)
    assert est.determinada is False
    assert "dos moldes" in (est.motivo or "")


def test_factor_de_compactacion_invalido() -> None:
    with pytest.raises(ValidacionError, match="factor"):
        estimar_cbr_95_mdd((), 2.0, factor=1.5)
