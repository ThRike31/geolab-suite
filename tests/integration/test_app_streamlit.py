"""Pruebas de humo de la aplicación Streamlit con ``AppTest``.

Cada página se ejecuta en una sesión aislada. No se valida el diseño visual
(no es verificable de forma fiable), sino que el enrutado carga cada módulo sin
excepciones y que la página de inicio muestra la identidad de GeoLab.
"""

from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path

import pytest
from pypdf import PdfReader
from streamlit.testing.v1 import AppTest

from core.granulometria import calcular_granulometria
from ui.pages import PAGINAS_ACADEMICAS, PAGINAS_COMPLETAS

pytestmark = pytest.mark.integration

NOMBRES = list(PAGINAS_ACADEMICAS)
APP = Path(__file__).resolve().parents[2] / "app.py"


def _app(pagina: str | None = None) -> AppTest:
    at = AppTest.from_file(str(APP), default_timeout=60)
    if pagina is not None:
        at.session_state["pagina_actual"] = pagina
        at.session_state["muestra"] = "PRUEBA-01"
    at.run()
    return at


def test_inicio_carga_sin_excepciones() -> None:
    at = _app()
    assert not at.exception
    texto = " ".join(bloque.value for bloque in at.markdown)
    assert "GeoLab" in texto


@pytest.mark.parametrize("pagina", NOMBRES)
def test_cada_pagina_carga_sin_excepciones(pagina: str) -> None:
    at = _app(pagina)
    assert not at.exception, f"La página {pagina!r} lanzó: {at.exception}"
    assert at.session_state["pagina_actual"] == pagina


def test_modo_demo_activa_sin_excepciones() -> None:
    at = AppTest.from_file(str(APP), default_timeout=60)
    at.session_state["modo_demo"] = True
    at.run()
    assert not at.exception
    assert at.session_state["modo_demo"] is True


@pytest.mark.parametrize(
    "pagina", [nombre for nombre in PAGINAS_COMPLETAS if nombre not in NOMBRES]
)
def test_paginas_del_perfil_completo_siguen_disponibles(pagina, monkeypatch) -> None:
    monkeypatch.setenv("GEOLAB_PERFIL", "completo")
    at = _app(pagina)
    assert not at.exception
    assert at.session_state["pagina_actual"] == pagina
    assert list(at.radio(key="pagina_actual").options) == list(PAGINAS_COMPLETAS)


def _ir(at: AppTest, indice: int) -> None:
    at.radio(key="pagina_actual").set_value(NOMBRES[indice]).run()
    assert not at.exception


def _registrar_muestra(at: AppTest, codigo: str) -> None:
    next(w for w in at.text_input if w.label == "Identificación de muestra").set_value(codigo)
    next(w for w in at.button if w.label == "Registrar muestra").click().run()
    assert not at.exception
    assert at.session_state["muestra"] == codigo


def _editar_humedad(at: AppTest, *, ediciones=None, filas_nuevas=()) -> None:
    # AppTest no expone acciones de edición. Enviar el mismo estado que envía el widget.
    widgets = at._tree.get_widget_states()
    editor_id = at.dataframe[0].proto.id
    datos = {"edited_rows": ediciones or {}, "added_rows": filas_nuevas, "deleted_rows": []}
    widgets.widgets.add(id=editor_id, string_value=json.dumps(datos))
    at._run(widgets)
    assert not at.exception


def test_tabla_editada_sobrevive_navegacion_y_cambio_de_muestra_limpia_datos() -> None:
    at = _app()
    _ir(at, 1)
    assert not at.dataframe
    _registrar_muestra(at, "CAL-01")
    fila = {
        "Espécimen": "C-01",
        "Masa recipiente (g)": 20.0,
        "Recipiente + suelo húmedo (g)": 110.0,
        "Recipiente + suelo seco (g)": 100.0,
    }
    _editar_humedad(at, filas_nuevas=[fila])
    at.button(key="btn_humedad").click().run()
    assert at.session_state["resultados"]["humedad"].promedio_pct == pytest.approx(12.5)
    assert at.session_state["meta_resultados"]["humedad"]["muestra"] == "CAL-01"
    _ir(at, 0)
    _ir(at, 1)
    assert at.session_state["resultados"]["humedad"].promedio_pct == pytest.approx(12.5)
    _editar_humedad(at, ediciones={1: {"Recipiente + suelo húmedo (g)": 120.0}})
    assert "humedad" not in at.session_state["resultados"]
    at.button(key="btn_humedad").click().run()
    assert at.session_state["resultados"]["humedad"].promedio_pct == pytest.approx(25)
    _registrar_muestra(at, "CAL-02")
    assert not at.session_state["resultados"]
    assert not at.session_state["borradores"]["humedad"].notna().any().any()


def test_pdf_academico_y_depuracion_del_resultado_dependiente(monkeypatch) -> None:
    monkeypatch.delenv("GEOLAB_PERFIL", raising=False)
    at = _app()
    assert list(at.radio(key="pagina_actual").options) == NOMBRES
    at.toggle[0].set_value(True).run()
    assert at.session_state["muestra"] == "DEMO-01"
    _ir(at, 1)
    at.button(key="btn_humedad").click().run()
    _ir(at, 2)
    at.number_input(key="gran_total__g1").set_value(1100.0).run()
    at.number_input(key="gran_fondo__g1").set_value(400.0).run()
    at.button(key="btn_gran").click().run()
    assert at.session_state["resultados"]["granulometria"].balance_cerrado
    _ir(at, 3)
    at.button(key="btn_ll").click().run()
    at.button(key="btn_lp").click().run()
    _ir(at, 4)
    at.button(key="btn_gs").click().run()
    _ir(at, 5)
    at.button(key="btn_clasificar").click().run()
    assert at.session_state["resultados"]["sucs"].determinado
    assert at.session_state["resultados"]["aashto"].determinado
    _ir(at, 6)
    at.button(key="btn_informe").click().run()
    lector = PdfReader(BytesIO(at.session_state["informe_bytes"]))
    texto = " ".join(" ".join(p.extract_text().split()) for p in lector.pages)
    assert len(lector.pages) < 8
    assert "DEMO-01" in texto and "Datos sintéticos" in texto
    assert "Proctor" not in texto and "Ensayo CBR" not in texto
    assert "400.00 g" in texto
    for registro in (
        "Recipiente + suelo húmedo",
        "Masa de suelo seco Ms",
        "17.5",
        "Índice de plasticidad IP",
        "Tamiz registrado",
        "LL − LP de Atterberg",
    ):
        assert registro in texto
    _ir(at, 2)
    assert at.number_input(key="gran_total__g1").value == 1100.0
    assert at.session_state["resultados"]["granulometria"].balance_cerrado
    assert at.session_state["informe_bytes"]
    at.number_input(key="gran_fondo__g1").set_value(399.60).run()
    assert not {"granulometria", "sucs", "aashto"}.intersection(at.session_state["resultados"])
    assert at.session_state["informe_bytes"] is None
    at.button(key="btn_gran").click().run()
    assert not at.session_state["resultados"]["granulometria"].balance_cerrado
    assert any("Resultados provisionales" in aviso.value for aviso in at.warning)
    assert at.table[0].value["Finos (%)"].iloc[0] != "No determinable"
    _ir(at, 5)
    assert at.button(key="btn_clasificar").proto.disabled
    assert not at.table
    aviso = next(w.value for w in at.warning if "Clasificación bloqueada" in w.value)
    assert all(
        fragmento in aviso for fragmento in ("bloqueada", "1100.00 g", "1099.60 g", "0.40 g")
    )
    assert not {"sucs", "aashto"}.intersection(at.session_state["resultados"])
    _ir(at, 2)
    at.number_input(key="gran_fondo__g1").set_value(400.0).run()
    at.button(key="btn_gran").click().run()
    _ir(at, 5)
    assert not at.button(key="btn_clasificar").proto.disabled
    at.button(key="btn_clasificar").click().run()
    assert at.session_state["resultados"]["sucs"].determinado
    assert at.session_state["resultados"]["aashto"].determinado


def test_clasificacion_manual_independiente_y_con_p200_compartido() -> None:
    at = _app(NOMBRES[5])
    at.checkbox(key="cls_manual__g0").check().run()
    for clave, valor in (("p10", 90.0), ("p40", 60.0), ("p200", 8.0)):
        at.number_input(key=f"cls_{clave}__g0").set_value(valor).run()
    at.checkbox(key="cls_np__g0").check().run()
    at.button(key="btn_clasificar").click().run()
    resultados = at.session_state["resultados"]
    assert not resultados["sucs"].determinado
    assert resultados["aashto"].simbolo == "A-3"


def test_clasificacion_automatica_excluye_base_con_sobretamano() -> None:
    at = _app(NOMBRES[5])
    filas = [("3 pulg.", 75, 100), ("N° 4", 4.75, 600), ("N° 200", 0.075, 250)]
    granulometria = calcular_granulometria(1000, filas, masa_fondo_g=50)
    assert granulometria.balance_cerrado
    at.session_state["resultados"] = {"granulometria": granulometria}
    at.button(key="btn_clasificar").click().run()
    assert any("75 mm" in aviso.value for aviso in at.warning)
    assert not at.session_state["resultados"]["sucs"].determinado
    assert not at.session_state["resultados"]["aashto"].determinado


def test_flujo_con_lavado_transfiere_finos_combinados_y_documenta_pesadas() -> None:
    at = _app()
    at.toggle[0].set_value(True).run()
    _ir(at, 2)
    at.checkbox(key="gran_lavado__g1").check().run()
    at.button(key="btn_gran").click().run()
    assert any("masa seca posterior" in error.value for error in at.error)
    at.number_input(key="gran_total__g1").set_value(1200.0).run()
    at.number_input(key="gran_post_lavado__g1").set_value(780.0).run()
    at.number_input(key="gran_finos_lavado__g1").set_value(420.0).run()
    at.number_input(key="gran_fondo__g1").set_value(80.0).run()
    at.button(key="btn_gran").click().run()
    resultado = at.session_state["resultados"]["granulometria"]
    assert resultado.balance_cerrado and resultado.pasa_n200 == pytest.approx(100 * 500 / 1200)
    assert at.session_state["graficas"]["granulometria"].startswith(b"\x89PNG")

    _ir(at, 3)
    at.button(key="btn_ll").click().run()
    at.button(key="btn_lp").click().run()
    _ir(at, 5)
    at.button(key="btn_clasificar").click().run()
    assert at.session_state["resultados"]["sucs"].simbolo == "SC"
    assert at.session_state["resultados"]["aashto"].etiqueta == "A-6 (2)"
    _ir(at, 6)
    at.button(key="btn_informe").click().run()
    pdf = PdfReader(BytesIO(at.session_state["informe_bytes"]))
    texto = " ".join(" ".join(p.extract_text().split()) for p in pdf.pages)
    for valor in (
        "Lavado previo y tamizado seco",
        "1200.00 g",
        "780.00 g",
        "420.00 g",
        "80.00 g",
        "Pesada independiente",
        "Diferencia de lavado",
        "41.67 %",
        "Lavado + fondo medido",
    ):
        assert valor in texto
    assert any(pagina.images for pagina in pdf.pages)

    _ir(at, 2)
    assert at.number_input(key="gran_post_lavado__g1").value == 780.0
    at.number_input(key="gran_finos_lavado__g1").set_value(419.0).run()
    assert not {"granulometria", "sucs", "aashto"} & at.session_state["resultados"].keys()
    assert at.session_state["informe_bytes"] is None
    at.button(key="btn_gran").click().run()
    _ir(at, 5)
    assert at.button(key="btn_clasificar").proto.disabled
    aviso = next(w.value for w in at.warning if "Clasificación bloqueada" in w.value)
    assert "1199.00 g" in aviso
    assert "Faltan **1.00 g** en el balance de lavado" in aviso
    assert not {"sucs", "aashto"}.intersection(at.session_state["resultados"])


def test_clasificacion_no_conduce_074_a_corte_normativo_de_075():
    at = _app(NOMBRES[5])
    filas = [("N° 200", 0.074, 710)]
    at.session_state["resultados"] = {
        "granulometria": calcular_granulometria(
            1000, filas, masa_fondo_g=70, masa_seca_post_lavado_g=780
        ),
    }
    at.button(key="btn_clasificar").click().run()
    assert any("GeoLab evita extrapolar" in aviso.value for aviso in at.warning)
    assert not at.session_state["resultados"]["sucs"].determinado
    assert not at.session_state["resultados"]["aashto"].determinado


def test_np_en_atterberg_se_registra_sin_lp_numerico() -> None:
    at = _app(NOMBRES[3])
    at.checkbox(key="limites_np__g0").check().run()
    at.button(key="btn_lp").click().run()
    assert at.session_state["resultados"]["limite_plastico"].es_np
    _ir(at, 5)
    assert "NP" in str(at.table[0].value)
