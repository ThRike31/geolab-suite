"""Captura normal de pesadas y tamices desde los editores de Streamlit."""

import json
from io import BytesIO

import pytest
from pypdf import PdfReader

from tests.integration.test_app_streamlit import NOMBRES, _app, _ir
from ui.pages._tamices import ASTM, LABORATORIO

pytestmark = pytest.mark.integration


def editar_tabla(at, clave, *, agregadas=(), editadas=None, borradas=()):
    # AppTest expone el editor como Arrow, sin método de edición de celdas.
    editor = next(
        e
        for e in at.dataframe
        if e.proto.id.endswith(f"-{clave}__g0") or f"-{clave}_editor_" in e.proto.id
    )
    widgets = at._tree.get_widget_states()
    datos = {"added_rows": agregadas, "edited_rows": editadas or {}, "deleted_rows": borradas}
    widgets.widgets.add(id=editor.proto.id, string_value=json.dumps(datos))
    at._run(widgets)
    assert not at.exception


def pesadas(tara, humeda, seca, golpes=None):
    datos = {
        "Masa recipiente (g)": tara,
        "Recipiente + suelo húmedo (g)": humeda,
        "Recipiente + suelo seco (g)": seca,
    }
    if golpes is not None:
        datos["Golpes (N)"] = golpes
    return datos


def test_plantilla_granulometrica_editable_y_fondo_independiente():
    at = _app(NOMBRES[2])
    serie = at.selectbox(key="gran_serie__g0")
    assert serie.value == LABORATORIO
    assert len(at.multiselect(key="gran_lab_seleccion__g0").options) == 22
    assert len(at.dataframe[0].value) == 12
    assert at.dataframe[0].value.iloc[-1].tolist()[:2] == ["N.º 200", 0.074]
    serie.set_value(ASTM).run()
    plantilla = at.dataframe[0].value
    assert len(plantilla) == 12
    assert plantilla.iloc[-1].tolist()[:2] == ["N.º 200", 0.075]
    assert plantilla["Peso retenido (g)"].isna().all()
    at.number_input(key="gran_total__g0").set_value(1000.0).run()
    at.button(key="btn_gran").click().run()
    assert any("masa medida en el fondo" in aviso.value for aviso in at.error)

    at.number_input(key="gran_fondo__g0").set_value(0.0).run()
    at.button(key="btn_gran").click().run()
    assert any("falta la masa retenida" in aviso.value for aviso in at.error)

    editar_tabla(
        at,
        "gran_astm",
        borradas=[i for i in range(12) if i not in (0, 7, 11)],
        editadas={
            0: {"Peso retenido (g)": 0},
            7: {"Peso retenido (g)": 299.996},
            11: {"Peso retenido (g)": 500},
        },
        agregadas=[
            {"Tamiz": "Personalizado", "Abertura (mm)": 1.23456, "Peso retenido (g)": 200.004}
        ],
    )
    at.button(key="btn_gran").click().run()
    resultado = at.session_state["resultados"]["granulometria"]
    assert resultado.fondo_medido and resultado.balance_cerrado
    assert resultado.masa_pan_g == 0
    assert [p.abertura_mm for p in resultado.puntos] == [75.0, 4.75, 1.23456, 0.075]
    assert resultado.puntos[2].peso_retenido_g == 200.004
    assert at.dataframe[0].value["Abertura (mm)"].tolist() == [75.0, 4.75, 1.23456, 0.075]
    detalle = at.dataframe[-1].value
    assert detalle.iloc[2][["Abertura (mm)", "Masa (g)"]].tolist() == ["1.235", "200.00"]
    _ir(at, 6)
    at.button(key="btn_informe").click().run()
    informe = PdfReader(BytesIO(at.session_state["informe_bytes"]))
    texto = " ".join(pagina.extract_text() for pagina in informe.pages)
    assert "Fondo medido" in texto and "Pasa N° 200 (0.075 mm)" in texto
    assert "ASTM E11" in texto and "Cu · Uniformidad" in texto
    assert "1.235" in texto and "1.23456" not in texto


def test_seleccion_orden_y_borradores_por_serie():
    at = _app(NOMBRES[2])
    at.button(key="gran_lab_todos__g0").click().run()
    assert len(at.dataframe[0].value) == 22
    at.button(key="gran_lab_limpiar__g0").click().run()
    assert at.dataframe[0].value.empty
    at.button(key="gran_lab_habitual__g0").click().run()
    assert len(at.dataframe[0].value) == 12
    at.multiselect(key="gran_lab_seleccion__g0").set_value([10, 21]).run()
    editar_tabla(
        at,
        "gran_lab",
        editadas={0: {"Tamiz": "N.º 4 local", "Abertura (mm)": 4.78, "Peso retenido (g)": 100}},
        agregadas=[{"Tamiz": "Intermedio", "Abertura (mm)": 8.2, "Peso retenido (g)": 900}],
    )
    assert at.dataframe[0].value["Tamiz"].tolist() == ["Intermedio", "N.º 4 local", "N.º 200"]
    editar_tabla(
        at,
        "gran_lab",
        editadas={
            0: {"Abertura (mm)": 1.5},
            2: {"Peso retenido (g)": 0.0},
        },
    )
    assert at.dataframe[0].value["Abertura (mm)"].tolist() == [4.78, 1.5, 0.074]
    at.multiselect(key="gran_lab_seleccion__g0").set_value([10, 21]).run()
    at.number_input(key="gran_total__g0").set_value(100).run()
    at.number_input(key="gran_fondo__g0").set_value(0).run()
    at.button(key="btn_gran").click().run()
    resultado = at.session_state["resultados"]["granulometria"]
    assert resultado.balance_cerrado
    assert resultado.abertura_n200_mm == 0.074 and resultado.pasa_n200 == 0.0
    assert len(resultado.puntos) == 2
    assert "Intermedio" not in str(at.session_state["meta_resultados"]["granulometria"]["entradas"])
    at.selectbox(key="gran_serie__g0").set_value(ASTM).run()
    assert "granulometria" not in at.session_state["resultados"]
    assert at.dataframe[0].value["Peso retenido (g)"].isna().all()
    at.selectbox(key="gran_serie__g0").set_value(LABORATORIO).run()
    assert at.dataframe[0].value["Peso retenido (g)"].tolist() == [100, 0]
    at.multiselect(key="gran_lab_seleccion__g0").select(22).run()
    assert at.dataframe[0].value["Peso retenido (g)"].tolist() == [100, 900, 0]
    editar_tabla(at, "gran_lab", borradas=[1])
    assert len(at.multiselect(key="gran_lab_seleccion__g0").options) == 22


@pytest.mark.parametrize(
    ("serie", "abertura", "estable"),
    [
        (LABORATORIO, 0.074, True),
        (LABORATORIO, 0.075, True),
        (ASTM, 0.075, True),
        (ASTM, 0.074, False),
    ],
)
def test_lavado_transfiere_el_corte_de_la_serie_con_trazabilidad(serie, abertura, estable):
    at = _app(NOMBRES[2])
    at.selectbox(key="gran_serie__g0").set_value(serie).run()
    editor = "gran_lab" if serie == LABORATORIO else "gran_astm"
    at.multiselect(key=f"{editor}_seleccion__g0").set_value([8, 10, 12, 16, 21]).run()
    editar_tabla(
        at,
        editor,
        editadas={
            0: {"Peso retenido (g)": 0},
            1: {"Peso retenido (g)": 500},
            2: {"Peso retenido (g)": 200},
            3: {"Peso retenido (g)": 60},
            4: {"Peso retenido (g)": 100, "Abertura (mm)": abertura},
        },
    )
    at.checkbox(key="gran_lavado__g0").check().run()
    at.number_input(key="gran_total__g0").set_value(1000).run()
    at.number_input(key="gran_fondo__g0").set_value(0).run()
    at.number_input(key="gran_post_lavado__g0").set_value(860).run()
    at.button(key="btn_gran").click().run()
    gran = at.session_state["resultados"]["granulometria"]
    assert gran.puntos[-1].abertura_mm == abertura
    pasante, procedencia, cotas = gran.corte_n200_para_clasificacion()
    assert gran.pasa_n200 == pytest.approx(14)
    if estable:
        assert cotas is None and pasante == gran.pasa_n200
    else:
        assert gran.pasa_n200 < pasante < cotas[1]
    assert gran.masa_pan_g == 0 and gran.masa_finos_lavado_g == 140
    _ir(at, 3)
    at.checkbox(key="limites_np__g0").check().run()
    at.button(key="btn_lp").click().run()
    _ir(at, 5)
    at.button(key="btn_clasificar").click().run()
    assert at.session_state["resultados"]["aashto"].determinado is estable
    if estable:
        assert at.session_state["resultados"]["aashto"].etiqueta == "A-1-a (0)"
    assert at.session_state["resultados"]["sucs"].determinado
    assert {"sucs", "aashto"} <= at.session_state["resultados"].keys()
    _ir(at, 6)
    at.button(key="btn_informe").click().run()
    informe = PdfReader(BytesIO(at.session_state["informe_bytes"]))
    texto = " ".join(" ".join(pagina.extract_text().split()) for pagina in informe.pages)
    assert procedencia.split(" · ")[0] in texto
    if serie == LABORATORIO:
        assert "Criterio de compatibilidad" in texto
        assert "Cotas del pasante" not in texto
    elif not estable:
        assert "Cotas del pasante" in texto
    assert any(pagina.images for pagina in informe.pages)
    _ir(at, 2)
    at.number_input(key="gran_fondo__g0").set_value(1).run()
    at.button(key="btn_gran").click().run()
    gran = at.session_state["resultados"]["granulometria"]
    assert not gran.balance_cerrado
    assert not {"sucs", "aashto"}.intersection(at.session_state["resultados"])


def test_atterberg_pesadas_previsualiza_valida_y_exporta_lecturas():
    at = _app(NOMBRES[3])
    assert not at.checkbox(key="limites_porcentajes__g0").value
    ll = [pesadas(21, 149, 121, 18), pesadas(22, 147, 122, 25), pesadas(23, 146, 123, 32)]
    lp = [pesadas(24, 137, 124), pesadas(25, 140, 125)]
    editar_tabla(at, "limite_liquido_pesadas", agregadas=ll, borradas=[0, 1, 2])
    assert any(
        "Estado" in vista.value.columns
        and vista.value["Humedad (%)"].tolist() == pytest.approx([28.0, 25.0, 23.0])
        for vista in at.dataframe
        if hasattr(vista.value, "columns")
    )
    editar_tabla(at, "limite_plastico_pesadas", agregadas=lp, borradas=[0, 1])
    at.button(key="btn_ll").click().run()
    at.button(key="btn_lp").click().run()
    resultados = at.session_state["resultados"]
    assert resultados["limite_liquido"].n_puntos == 3
    assert resultados["limite_plastico"].limite_plastico_pct == pytest.approx(14)
    ll = resultados["limite_liquido"].limite_liquido_pct
    ip_decimal = ll - 14
    assert at.table[0].value.iloc[0].tolist() == [f"{ll:.2f}", "14.00", f"{ip_decimal:.2f}"]
    assert any("Reporte al entero" in aviso.value for aviso in at.caption)
    entradas = at.session_state["meta_resultados"]["limite_plastico"]["entradas"]
    assert [fila[0] for fila in entradas[1:]] == [1, 2]
    assert entradas[2][1:] == pytest.approx([25, 140, 125, 15])
    _ir(at, 5)
    at.button(key="btn_clasificar").click().run()
    assert {"sucs", "aashto"} <= at.session_state["resultados"].keys()
    _ir(at, 6)
    at.button(key="btn_informe").click().run()
    pdf = PdfReader(BytesIO(at.session_state["informe_bytes"]))
    texto = " ".join(" ".join(p.extract_text().split()) for p in pdf.pages)
    assert texto.count("Masa recipiente (g)") == 2
    assert "18 21.00 149.00 121.00 28.00" in texto
    assert f"{ip_decimal:.2f} %" in texto and "Valores de reporte al entero" in texto
    assert "2 25.00 140.00 125.00 15.00" in texto

    _ir(at, 3)
    editar_tabla(
        at, "limite_plastico_pesadas", editadas={0: {"Recipiente + suelo húmedo (g)": 120}}
    )
    assert not {"limite_plastico", "sucs", "aashto"} & at.session_state["resultados"].keys()
    assert at.session_state["informe_bytes"] is None
    at.button(key="btn_lp").click().run()
    assert any("no puede ser menor" in aviso.value for aviso in at.error)
    assert "limite_liquido" in at.session_state["resultados"]


def test_modalidad_alternativa_conserva_humedades_y_borrador_de_pesadas():
    at = _app(NOMBRES[3])
    editar_tabla(at, "limite_plastico_pesadas", agregadas=[pesadas(24, 137, 124)])
    at.checkbox(key="limites_porcentajes__g0").check().run()
    editar_tabla(
        at,
        "limite_liquido",
        agregadas=[
            {"Golpes (N)": golpes, "Humedad (%)": humedad}
            for golpes, humedad in ((18, 28), (25, 25), (32, 23))
        ],
    )
    editar_tabla(
        at,
        "limite_plastico",
        agregadas=[
            {"Determinación": "1", "Límite plástico (%)": 13},
            {"Determinación": "2", "Límite plástico (%)": 15},
        ],
    )
    at.button(key="btn_lp").click().run()
    at.button(key="btn_ll").click().run()
    assert at.session_state["resultados"]["limite_plastico"].limite_plastico_pct == 14
    assert at.session_state["resultados"]["limite_liquido"].n_puntos == 3
    at.checkbox(key="limites_porcentajes__g0").uncheck().run()
    assert "limite_plastico" not in at.session_state["resultados"]
    assert at.session_state["borradores"]["limite_plastico_pesadas"].iloc[-1].tolist() == [
        24,
        137,
        124,
    ]
