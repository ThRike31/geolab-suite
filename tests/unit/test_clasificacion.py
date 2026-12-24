"""Pruebas de clasificación SUCS (ASTM D2487) y AASHTO M 145.

Cada caso fue construido a partir de los criterios normativos y los valores
esperados se indican explícitamente en el nombre o en el comentario.
"""

from __future__ import annotations

import pytest

from core.clasificacion import clasificar_aashto, clasificar_sucs
from utils.excepciones import ValidacionError


# --------------------------------------------------------------------------- #
# SUCS
# --------------------------------------------------------------------------- #
def test_sucs_arcilla_alta_plasticidad_ch() -> None:
    # Finos 60 %, LL 60, IP 35 ≥ 0.73·(60−20) = 29.2.
    r = clasificar_sucs(10, 30, 60, 60.0, 35.0)
    assert r.determinado
    assert r.simbolo == "CH"
    assert r.grupo == "fino"


def test_sucs_arcilla_baja_plasticidad_cl() -> None:
    r = clasificar_sucs(0, 40, 60, 35.0, 15.0)
    assert r.simbolo == "CL"


def test_sucs_limo_baja_plasticidad_ml() -> None:
    # IP 3 < 4 → ML.
    r = clasificar_sucs(0, 40, 60, 30.0, 3.0)
    assert r.simbolo == "ML"


def test_sucs_frontera_cl_ml() -> None:
    # LL 25 → línea A = 3.65; IP 5 está entre 4 y 7 y sobre la línea A.
    r = clasificar_sucs(0, 40, 60, 25.0, 5.0)
    assert r.simbolo == "CL-ML"


def test_sucs_limo_alta_plasticidad_mh() -> None:
    # LL 60, IP 20 < 29.2 y LL ≥ 50 → MH.
    r = clasificar_sucs(0, 40, 60, 60.0, 20.0)
    assert r.simbolo == "MH"


def test_sucs_fino_sin_limites_es_indeterminado() -> None:
    r = clasificar_sucs(0, 40, 60, None, None)
    assert r.determinado is False
    assert r.etiqueta == "Indeterminada"
    assert r.grupo == "fino"
    assert r.motivo is not None


def test_sucs_fino_no_plastico_es_ml() -> None:
    r = clasificar_sucs(0, 40, 60, 30, None, es_np=True)
    assert r.simbolo == "ML"


def test_sucs_organico_no_se_infiere() -> None:
    r = clasificar_sucs(0, 40, 60, 50.0, 25.0, es_organico=True)
    assert r.determinado is False
    assert "orgánicos" in (r.motivo or "")


def test_sucs_grava_bien_graduada_gw() -> None:
    # Finos 4 % < 5 %; Cu 10 ≥ 4 y Cc 2 en [1, 3].
    r = clasificar_sucs(71, 25, 4, cu=10.0, cc=2.0)
    assert r.determinado
    assert r.simbolo == "GW"


def test_sucs_grava_mal_graduada_por_cu() -> None:
    r = clasificar_sucs(71, 25, 4, cu=3.0, cc=2.0)
    assert r.simbolo == "GP"


def test_sucs_grava_mal_graduada_por_cc() -> None:
    r = clasificar_sucs(71, 25, 4, cu=10.0, cc=4.0)
    assert r.simbolo == "GP"


def test_sucs_arena_bien_graduada_requiere_cu_6() -> None:
    r = clasificar_sucs(10, 86, 4, cu=5.0, cc=2.0)
    assert r.simbolo == "SP"
    r2 = clasificar_sucs(10, 86, 4, cu=6.0, cc=2.0)
    assert r2.simbolo == "SW"


def test_sucs_grueso_pocos_finos_sin_cu_es_indeterminado() -> None:
    r = clasificar_sucs(71, 25, 4)
    assert r.determinado is False
    assert r.grupo == "G"
    assert "Cu y Cc" in (r.motivo or "")


def test_sucs_grava_arcillosa_gc() -> None:
    # Finos 20 % > 12 %; LL 35 e IP 15 → CL → GC.
    r = clasificar_sucs(55, 25, 20, 35.0, 15.0)
    assert r.simbolo == "GC"


def test_sucs_grava_limosa_gm() -> None:
    r = clasificar_sucs(55, 25, 20, 30.0, 3.0)
    assert r.simbolo == "GM"


def test_sucs_grueso_muchos_finos_sin_limites_es_indeterminado() -> None:
    r = clasificar_sucs(55, 25, 20)
    assert r.determinado is False
    assert r.grupo == "G"


def test_sucs_simbolo_dual_entre_5_y_12_por_ciento() -> None:
    r = clasificar_sucs(60, 30, 10, 35.0, 15.0, cu=8.0, cc=2.0)
    assert r.determinado
    assert r.simbolo == "GW-GC"


def test_sucs_simbolo_dual_finos_limo_arcillosos() -> None:
    r = clasificar_sucs(60, 30, 10, 25.0, 5.0, cu=8.0, cc=2.0)
    assert r.simbolo == "GW-GC"


def test_sucs_dual_sin_datos_es_indeterminado() -> None:
    r = clasificar_sucs(60, 30, 10)
    assert r.determinado is False
    assert "5–12" in (r.motivo or "")


def test_sucs_suma_de_porcentajes_invalida() -> None:
    with pytest.raises(ValidacionError, match="debe ser 100"):
        clasificar_sucs(10, 50, 30)


def test_sucs_porcentaje_negativo() -> None:
    with pytest.raises(ValidacionError):
        clasificar_sucs(-1, 71, 30)


# --------------------------------------------------------------------------- #
# AASHTO
# --------------------------------------------------------------------------- #
def test_aashto_a_1_a() -> None:
    r = clasificar_aashto(10, 25, 45, 20.0, 4.0)
    assert r.determinado
    assert r.simbolo == "A-1-a"
    assert r.indice_grupo == 0


def test_aashto_a_1_b() -> None:
    r = clasificar_aashto(20, 40, 60, 20.0, 5.0)
    assert r.simbolo == "A-1-b"


def test_aashto_a_3_no_plastico() -> None:
    r = clasificar_aashto(8, 55, 90, es_np=True)
    assert r.simbolo == "A-3"
    assert r.indice_grupo == 0


def test_aashto_a_2_4() -> None:
    r = clasificar_aashto(30, 60, 90, 35.0, 8.0)
    assert r.simbolo == "A-2-4"


def test_aashto_a_2_5() -> None:
    r = clasificar_aashto(30, 60, 90, 45.0, 8.0)
    assert r.simbolo == "A-2-5"


def test_aashto_a_2_6_y_su_indice_de_grupo() -> None:
    # IG = 0.01·(30−15)·(12−10) = 0.30 → 0.
    r = clasificar_aashto(30, 60, 90, 35.0, 12.0)
    assert r.simbolo == "A-2-6"
    assert r.indice_grupo == 0


def test_aashto_a_2_7() -> None:
    r = clasificar_aashto(30, 60, 90, 45.0, 12.0)
    assert r.simbolo == "A-2-7"


def test_aashto_a_4_y_su_indice_de_grupo() -> None:
    # IG = 25·(0.2 − 0.025) − 0.90 = 3.475.
    r = clasificar_aashto(60, 80, 100, 35.0, 8.0)
    assert r.simbolo == "A-4"
    assert r.indice_grupo == 3


def test_aashto_a_5_y_su_indice_de_grupo() -> None:
    # IG = 25·(0.2 + 0.025) − 0.90 = 4.725.
    r = clasificar_aashto(60, 80, 100, 45.0, 8.0)
    assert r.simbolo == "A-5"
    assert r.indice_grupo == 5


def test_aashto_a_6_y_su_indice_de_grupo() -> None:
    # IG = 35·(0.2 − 0.025) + 0.01·55·5 = 8.875.
    r = clasificar_aashto(70, 80, 100, 35.0, 15.0)
    assert r.simbolo == "A-6"
    assert r.indice_grupo == 9


def test_aashto_a_7_5() -> None:
    # IP 25 ≤ LL−30 = 30 → A-7-5.
    r = clasificar_aashto(80, 90, 100, 60.0, 25.0)
    assert r.simbolo == "A-7-5"


def test_aashto_a_7_6() -> None:
    # IP 35 > LL−30 = 30 → A-7-6.
    r = clasificar_aashto(80, 90, 100, 60.0, 35.0)
    assert r.simbolo == "A-7-6"


def test_aashto_a_2_sin_limites_es_indeterminado() -> None:
    r = clasificar_aashto(30, 60, 90)
    assert r.determinado is False
    assert r.etiqueta == "Indeterminada"


def test_aashto_finos_sin_limites_es_indeterminado() -> None:
    r = clasificar_aashto(60, 80, 100)
    assert r.determinado is False


def test_aashto_orden_de_tamices_invalido() -> None:
    with pytest.raises(ValidacionError, match="N°10"):
        clasificar_aashto(60, 50, 40, 30.0, 10.0)


def test_aashto_etiqueta_incluye_indice() -> None:
    r = clasificar_aashto(70, 80, 100, 35.0, 15.0)
    assert r.etiqueta == "A-6 (9)"
    assert "arcilloso" in r.descripcion


def test_aashto_a_3_exige_np_explicito_con_ip_cero() -> None:
    r = clasificar_aashto(8, 55, 90, 20, 0)
    assert not r.determinado
    assert "NP" in (r.motivo or "")


def test_tamices_ausentes_devuelven_motivos_en_vez_de_ceros() -> None:
    sucs = clasificar_sucs(None, None, 0, 20, 5)
    aashto = clasificar_aashto(None, 50, 90, 20, 5)
    assert not sucs.determinado and "% grava" in (sucs.motivo or "")
    assert not aashto.determinado and "N° 200" in (aashto.motivo or "")


@pytest.mark.parametrize(("ll", "ip"), [(-1, -2), (10, 11), (float("nan"), 0)])
def test_clasificadores_rechazan_plasticidad_incoherente(ll, ip) -> None:
    with pytest.raises(ValidacionError):
        clasificar_sucs(10, 20, 70, ll, ip)
    with pytest.raises(ValidacionError):
        clasificar_aashto(70, 80, 90, ll, ip)
