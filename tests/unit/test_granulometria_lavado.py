"""Balances sintéticos de tamizado seco y de una serie lavada."""

from dataclasses import replace

import pytest

from core.granulometria import SERIE_FORMATO_LABORATORIO, calcular_granulometria
from utils.excepciones import ValidacionError

TAMICES = [
    ("N° 4", 4.75, 200),
    ("N° 10", 2.0, 250),
    ("N° 40", 0.425, 200),
    ("N° 200", 0.075, 130),
]


@pytest.mark.parametrize("fino_medido", [None, 170])
def test_lavado_y_fondo_integran_el_pasante_sobre_masa_inicial(fino_medido):
    r = calcular_granulometria(
        1000,
        TAMICES,
        masa_fondo_g=50,
        masa_seca_post_lavado_g=830,
        masa_finos_lavado_medida_g=fino_medido,
    )
    assert r.lavado_previo and r.balance_cerrado
    assert (r.peso_total_g, r.masa_seca_post_lavado_g, r.masa_finos_lavado_g, r.masa_pan_g) == (
        1000,
        830,
        170,
        50,
    )
    assert r.diferencia_lavado_g == (0 if fino_medido is not None else None)
    assert [p.pct_retenido for p in r.puntos] == pytest.approx([20, 25, 20, 13])
    assert [p.pct_retenido_acumulado for p in r.puntos] == pytest.approx([20, 45, 65, 78])
    assert [p.pct_pasa for p in r.puntos] == pytest.approx([80, 55, 35, 22])
    assert (r.grava_pct, r.arena_pct, r.finos_pct) == pytest.approx((20, 58, 22))
    assert r.fracciones_experimentales == pytest.approx((20, 58, 22))
    assert r.pasa_n200 == pytest.approx(22)
    assert r.d10 is None  # El lavado no permite conocer la distribución bajo N° 200.


def test_resumen_experimental_usa_cortes_medidos_y_no_interpolados():
    r = calcular_granulometria(
        1000,
        [
            ("9.5 mm", 9.5, 100),
            ("N.º 4", 4.78, 360),
            ("Nº 10", 2.0, 100),
            ("N° 40", 0.426, 130),
            ("#200", 0.074, 100),
        ],
        masa_fondo_g=10,
        masa_seca_post_lavado_g=800,
    )
    assert r.fracciones_experimentales == pytest.approx((46, 33, 21))
    assert r.tamices_experimentales[4].pct_pasa == pytest.approx(54)
    assert r.tamices_experimentales[40].pct_pasa == pytest.approx(31)
    assert r.pasa_n4 < 54 and r.pasa_n40 < 31
    assert r.pasa_n200 == pytest.approx(21)


def test_corte_experimental_ambiguo_no_se_reemplaza_por_el_nominal():
    r = calcular_granulometria(
        1000,
        [("N.º 4", 4.78, 200), ("N° 4", 4.75, 100), ("Tamiz fino", 0.075, 600)],
        masa_fondo_g=100,
    )
    assert r.pasa_n4 == pytest.approx(70)
    assert r.tamices_experimentales[4] is None
    assert r.fracciones_experimentales == (None, None, 10)


def test_formato_de_laboratorio_exige_un_corte_n200_registrado_sin_ambiguedad():
    r = calcular_granulometria(
        100,
        [("N° 200", 0.075, 40), ("N.º 200", 0.074, 40)],
        masa_fondo_g=20,
    )
    laboratorio = replace(r, serie_tamices=SERIE_FORMATO_LABORATORIO)
    assert r.corte_n200_para_clasificacion()[0] == 60
    assert laboratorio.corte_n200_para_clasificacion()[0] is None


def test_tamizado_seco_conserva_el_denominador_y_pasante_del_fondo():
    r = calcular_granulometria(830, TAMICES, masa_fondo_g=50)
    assert not r.lavado_previo and r.balance_cerrado
    assert r.masa_finos_lavado_g is None
    assert r.origen_pasante(0.075) == "Tamiz registrado"
    assert r.pasa_n200 == pytest.approx(100 * 50 / 830)


def test_lavado_no_asigna_a_finos_la_perdida_posterior():
    r = calcular_granulometria(1000, TAMICES, masa_fondo_g=45, masa_seca_post_lavado_g=830)
    assert not r.balance_cerrado
    assert r.diferencia_masa_g == 5
    assert r.masa_finos_lavado_g == 170
    assert r.pasa_n200 == pytest.approx(21.5)
    assert 100 - r.puntos[-1].pct_retenido_acumulado == 22


def test_las_diferencias_opuestas_no_se_cancelan_para_el_traspaso():
    r = calcular_granulometria(
        1000,
        TAMICES,
        masa_fondo_g=55,
        masa_seca_post_lavado_g=830,
        masa_finos_lavado_medida_g=165,
    )
    assert r.diferencia_lavado_g == 5
    assert r.diferencia_masa_g == -5
    assert r.pasa_n200 == pytest.approx(22)
    assert not r.balance_cerrado


def test_fondo_vacio_y_fondo_cero_son_estados_distintos():
    estimado = calcular_granulometria(1000, TAMICES, masa_seca_post_lavado_g=780)
    medido = calcular_granulometria(1000, TAMICES, masa_seca_post_lavado_g=780, masa_fondo_g=0)
    assert estimado.masa_pan_g == medido.masa_pan_g == 0
    assert not estimado.balance_cerrado and medido.balance_cerrado
    assert estimado.pasa_n200 == medido.pasa_n200 == pytest.approx(22)


def test_abertura_074_se_conserva_en_lugar_de_asumir_075():
    r = calcular_granulometria(
        1000,
        [*TAMICES[:-1], ("N° 200", 0.074, 130)],
        masa_seca_post_lavado_g=830,
        masa_fondo_g=50,
    )
    assert r.balance_cerrado
    assert r.abertura_n200_mm == 0.074
    assert r.pasa_n200 == pytest.approx(22)
    assert any("no se transfiere" in a for a in r.advertencias)


@pytest.mark.parametrize(
    ("opciones", "filas", "motivo"),
    [
        ({"masa_seca_post_lavado_g": 1001}, TAMICES, "supera la masa seca inicial"),
        ({"masa_seca_post_lavado_g": 779}, TAMICES, "supera la masa seca posterior"),
        ({"masa_finos_lavado_medida_g": 170}, TAMICES, "indique la masa seca posterior"),
        (
            {"masa_seca_post_lavado_g": 830, "masa_finos_lavado_medida_g": -1},
            TAMICES,
            "Finos|finos",
        ),
        ({"masa_seca_post_lavado_g": 830}, TAMICES[:-1], "único N° 200"),
        ({"masa_seca_post_lavado_g": 830}, [*TAMICES, ("menor", 0.06, 0)], "último tamiz"),
    ],
)
def test_pesadas_y_serie_incoherentes_resultan_invalidas(opciones, filas, motivo):
    with pytest.raises(ValidacionError, match=motivo):
        calcular_granulometria(1000, filas, **opciones)
