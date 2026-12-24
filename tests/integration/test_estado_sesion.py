"""Pruebas de aislamiento y trazabilidad del estado de sesión.

El estado de Streamlit se ejecuta en modo *bare*; se limpia antes de cada prueba
para garantizar que cada caso parte de una sesión vacía.
"""

from __future__ import annotations

import pytest
import streamlit as st

from ui import state
from utils.excepciones import GeoLabError

pytestmark = pytest.mark.integration


@pytest.fixture(autouse=True)
def _sesion_limpia():
    st.session_state.clear()
    state.inicializar_estado()
    yield
    st.session_state.clear()


def test_inicializar_estado_crea_claves_base() -> None:
    for clave in (
        "resultados",
        "graficas",
        "meta_resultados",
        "modo_demo",
        "generacion",
        "informe_bytes",
        "informe_nombre",
        "informe_generado",
        "mensaje_global",
    ):
        assert clave in st.session_state


def test_guardar_resultado_registra_procedencia_y_figura() -> None:
    st.session_state.muestra = "M-01"
    entradas = [["Masa (g)"], [110.0]]
    state.guardar_resultado(
        "humedad", {"valor": 12.3}, figura=b"png", firma="abc", entradas=entradas
    )
    entradas[1][0] = 999.0
    assert st.session_state.resultados["humedad"] == {"valor": 12.3}
    assert st.session_state.graficas["humedad"] == b"png"
    meta = st.session_state.meta_resultados["humedad"]
    assert meta["firma"] == "abc"
    assert meta["modo_demo"] is False
    assert meta["fecha"]
    assert meta["muestra"] == "M-01"
    assert meta["entradas"][1] == [110.0]


def test_guardar_resultado_sin_figura_elimina_la_anterior() -> None:
    state.guardar_resultado("humedad", 1, figura=b"vieja")
    state.guardar_resultado("humedad", 2)
    assert "humedad" not in st.session_state.graficas


def test_cambiar_granulometria_invalida_clasificaciones() -> None:
    state.guardar_resultado("sucs", "clasificacion-sucs")
    state.guardar_resultado("aashto", "clasificacion-aashto")
    state.guardar_resultado("humedad", "humedad")
    state.guardar_resultado("granulometria", "nueva-granulometria")
    assert "sucs" not in st.session_state.resultados
    assert "aashto" not in st.session_state.resultados
    assert st.session_state.resultados["humedad"] == "humedad"


def test_cambiar_limites_invalida_clasificaciones() -> None:
    state.guardar_resultado("sucs", "s")
    state.guardar_resultado("limite_liquido", "ll")
    assert "sucs" not in st.session_state.resultados


def test_cambiar_proctor_no_invalida_otros_resultados() -> None:
    state.guardar_resultado("humedad", "h")
    state.guardar_resultado("proctor", "p")
    assert st.session_state.resultados == {"humedad": "h", "proctor": "p"}


def test_guardar_resultado_invalida_informe_generado() -> None:
    st.session_state.informe_bytes = b"pdf"
    st.session_state.informe_nombre = "x.pdf"
    st.session_state.informe_generado = "2026-12-13T10:00:00"
    state.guardar_resultado("humedad", 1)
    assert st.session_state.informe_bytes is None
    assert st.session_state.informe_nombre is None
    assert st.session_state.informe_generado is None


def test_modo_demo_excluyente_limpia_y_aumenta_generacion() -> None:
    state.guardar_resultado("humedad", 1)
    generacion_inicial = st.session_state.generacion
    st.session_state.modo_demo = True
    state.cambiar_modo()
    assert st.session_state.resultados == {}
    assert st.session_state.graficas == {}
    assert st.session_state.generacion == generacion_inicial + 1
    assert "demostración" in st.session_state.mensaje_global


def test_resultado_de_otro_modo_se_descarta() -> None:
    state.guardar_resultado("humedad", 1)  # guardado como dato real
    st.session_state.modo_demo = True
    assert state.resultado_actual("humedad") is None
    assert "humedad" not in st.session_state.resultados


def test_firma_distinta_invalida_resultado() -> None:
    state.guardar_resultado("humedad", 1, firma="firma-vieja")
    assert state.resultado_vigente("humedad", "firma-nueva") is None
    assert "humedad" not in st.session_state.resultados


def test_firma_obsoleta_limpia_tambien_dependencias_y_pdf() -> None:
    state.guardar_resultado("granulometria", 1, firma="anterior")
    state.guardar_resultado("sucs", 2, figura=b"png")
    state.guardar_resultado("aashto", 3)
    st.session_state.informe_bytes = b"pdf"
    assert state.resultado_vigente("granulometria", "actual") is None
    assert not st.session_state.resultados
    assert not st.session_state.graficas
    assert not st.session_state.meta_resultados
    assert st.session_state.informe_bytes is None


def test_firma_igual_mantiene_resultado() -> None:
    state.guardar_resultado("humedad", 1, firma="firma")
    assert state.resultado_vigente("humedad", "firma") == 1


def test_firma_datos_es_estable_y_sensible() -> None:
    assert state.firma_datos(1, [2, 3]) == state.firma_datos(1, [2, 3])
    assert state.firma_datos(1, [2, 3]) != state.firma_datos(1, [2, 4])


def test_limpiar_resultados_sin_incrementar_conserva_generacion() -> None:
    st.session_state.generacion = 4
    state.guardar_resultado("humedad", 1)
    state.limpiar_resultados()
    assert st.session_state.generacion == 4
    assert st.session_state.resultados == {}


def test_reiniciar_sesion_incrementa_generacion() -> None:
    st.session_state.generacion = 2
    state.guardar_resultado("humedad", 1)
    state.reiniciar_sesion()
    assert st.session_state.generacion == 3
    assert st.session_state.resultados == {}
    assert "borraron" in st.session_state.mensaje_global


def test_clave_widget_cambia_con_generacion() -> None:
    st.session_state.generacion = 0
    assert state.clave_widget("editor") == "editor__g0"
    st.session_state.generacion = 2
    assert state.clave_widget("editor") == "editor__g2"


def test_registrar_y_mostrar_mensaje_global() -> None:
    state.registrar_mensaje("Aviso", tipo="warning")
    assert st.session_state.mensaje_global == {"tipo": "warning", "texto": "Aviso"}
    state.mostrar_mensaje_global()
    assert st.session_state.mensaje_global is None


def test_validar_resultado_rechaza_none() -> None:
    with pytest.raises(GeoLabError, match="no produjo un resultado"):
        state.validar_resultado_para_guardar(None)
