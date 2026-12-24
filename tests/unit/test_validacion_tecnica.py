"""Casos de referencia y cálculos independientes de la etapa de validación."""

import pytest

from core.atterberg import calcular_limite_liquido, calcular_limite_plastico, limites_para_reporte
from core.clasificacion import clasificar_aashto, clasificar_sucs
from core.granulometria import calcular_granulometria
from core.gravedad_especifica import calcular_gravedad_especifica
from core.humedad import calcular_humedad


def test_vt_humedad_base_masa_seca():
    r = calcular_humedad([{"id": "VT-H1", "mc": 20, "mcms": 120, "mcds": 60}])
    assert r.especimenes[0].masa_agua_g == 60
    assert r.especimenes[0].masa_solidos_g == 40
    assert r.promedio_pct == 150


def test_vt_tamizado_interpolacion_y_coeficientes():
    filas = [("A", 16, 0), ("B", 4, 300), ("C", 1, 400), ("D", 0.1, 200), ("200", 0.075, 50)]
    r = calcular_granulometria(1000, filas, masa_fondo_g=50)
    assert r.balance_cerrado and r.pasa_n200 == 5
    assert [p.pct_pasa for p in r.puntos] == pytest.approx([100, 70, 30, 10, 5])
    assert (r.d10, r.d30, r.d60) == pytest.approx((0.1, 1, 2.8284271247))
    assert (r.cu, r.cc) == pytest.approx((28.284271247, 3.535533906))


def test_vt_tamizado_d10_no_es_unico_en_meseta():
    filas = [("N° 4", 4.75, 200), ("N° 40", 0.425, 700), ("N° 200", 0.075, 0)]
    r = calcular_granulometria(1000, filas, masa_fondo_g=100)
    assert r.puntos[1].pct_pasa == r.puntos[2].pct_pasa == 10
    assert r.d10 is None and r.cu is None and r.cc is None


def test_vt_balance_numerico_y_control_de_traspaso():
    cifras = [("N° 4", 4.75, 0.1), ("N° 200", 0.075, 0.2)]
    assert calcular_granulometria(0.3, cifras, masa_fondo_g=0).balance_cerrado
    resultado = calcular_granulometria(
        1000, [("N° 4", 4.75, 400), ("N° 200", 0.075, 500)], masa_fondo_g=99
    )
    assert resultado.diferencia_masa_g == 1
    assert resultado.pasa_n200 == pytest.approx(9.9)
    assert not resultado.balance_cerrado
    assert not any("supera el umbral" in aviso for aviso in resultado.advertencias)


def test_vt_atterberg_humedad_alta_y_limites_enteros():
    ll = calcular_limite_liquido([(16, 123.876401), (25, 120), (32, 117.855801)])
    lp = calcular_limite_plastico([104.1, 104.7])
    assert ll.limite_liquido_pct == pytest.approx(120, abs=1e-6)
    assert limites_para_reporte(ll.limite_liquido_pct, lp.limite_plastico_pct) == (120, 104, 16)
    assert limites_para_reporte(40.4, 39.6) == (40, 40, None)
    assert limites_para_reporte(40.6, 39.4) == (41, 39, 2)


def test_vt_atterberg_verifica_bandas_sin_confundir_con_control_interno():
    insuficiente = calcular_limite_liquido([(11, 36), (25, 30), (39, 27)])
    suficiente = calcular_limite_liquido([(16, 36), (24, 30), (33, 27)])
    assert any("15–25, 20–30 y 25–35" in aviso for aviso in insuficiente.advertencias)
    assert not any("ASTM D4318-17e1" in aviso for aviso in suficiente.advertencias)


def test_vt_gravedad_especifica_con_correccion_fuera_de_20_c():
    r = calcular_gravedad_especifica(50, 650, 681, 40)
    assert r.gs_ensayo == pytest.approx(2.6315789474)
    assert r.factor_k == pytest.approx(0.99399770, abs=1e-7)
    assert r.gs_20c == pytest.approx(2.61578342, abs=1e-7)


@pytest.mark.parametrize(
    ("finos", "simbolo"),
    [(4.99, "GW"), (5, "GW-GC"), (12, "GW-GC"), (12.01, "GC-GM"), (49.99, "GC-GM"), (50, "CL-ML")],
)
def test_vt_sucs_fronteras_y_cl_ml(finos, simbolo):
    assert clasificar_sucs(50, 50 - finos, finos, 25, 5, cu=4, cc=1).simbolo == simbolo


def test_vt_sucs_linea_a_empate_grueso_y_np():
    assert clasificar_sucs(10, 20, 70, 30, 7.3).simbolo == "CL"
    assert clasificar_sucs(10, 20, 70, 30, 7.29).simbolo == "ML"
    assert clasificar_sucs(48, 48, 4, cu=6, cc=3).simbolo == "SW"
    assert clasificar_sucs(10, 20, 70, 50, es_np=True).simbolo == "MH"
    assert not clasificar_sucs(10, 20, 70, es_np=True).determinado
    assert clasificar_sucs(10, 70, 20, es_np=True).simbolo == "SM"
    assert clasificar_sucs(10, 20, 70, 25, 3.99).simbolo == "ML"
    assert clasificar_sucs(10, 20, 70, 25, 4).simbolo == "CL-ML"
    assert clasificar_sucs(10, 20, 70, 25, 7).simbolo == "CL-ML"
    assert clasificar_sucs(10, 20, 70, 25, 7.01).simbolo == "CL"
    assert clasificar_sucs(10, 20, 70, 49.99, 25).simbolo == "CL"
    assert clasificar_sucs(10, 20, 70, 50, 25).simbolo == "CH"


@pytest.mark.parametrize(
    ("f200", "p40", "ll", "ip", "np", "etiqueta"),
    [
        (35.49, 70, 40, 15, False, "A-2-6 (1)"),
        (35.51, 70, 40, 15, False, "A-6 (1)"),
        (8, 50.6, None, None, True, "A-3 (0)"),
        (8, 50.4, None, None, True, "A-1-b (0)"),
        (60, 80, 25, 1, False, "A-4 (0)"),
        (55, 80, 40, 25, False, "A-6 (10)"),
        (80, 90, 90, 50, False, "A-7-5 (46)"),
        (30, 65, 50, 30, False, "A-2-7 (3)"),
        (25, 65, 40, 15, False, "A-2-6 (0)"),
        (25, 65, 40, 25, False, "A-2-6 (2)"),
        (50, 75, 50, 20, False, "A-7-5 (7)"),
        (50, 75, 50, 21, False, "A-7-6 (8)"),
        (60, 80, 40.49, 10.49, False, "A-4 (5)"),
        (60, 80, 40.51, 10.49, False, "A-5 (5)"),
        (60, 80, 40.49, 10.51, False, "A-6 (5)"),
    ],
)
def test_vt_aashto_fronteras_y_ejemplos_de_m145(f200, p40, ll, ip, np, etiqueta):
    assert clasificar_aashto(f200, p40, 95, ll, ip, es_np=np).etiqueta == etiqueta
