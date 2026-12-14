"""GeoLab Suite — aplicación Streamlit delgada.

La lógica de cálculo vive en :mod:`core`, las gráficas y el PDF en
:mod:`services`, y cada ensayo en su propia página de :mod:`ui.pages`.
"""

from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="GeoLab Suite — Mecánica de suelos",
    page_icon="🧪",
    layout="wide",
    initial_sidebar_state="expanded",
)

from ui.componentes import cabecera  # noqa: E402
from ui.pages import PAGINAS  # noqa: E402
from ui.state import (  # noqa: E402
    cambiar_modo,
    inicializar_estado,
    mostrar_mensaje_global,
    reiniciar_sesion,
)
from ui.theme import cargar_css  # noqa: E402


def main() -> None:
    inicializar_estado()
    cargar_css()
    cabecera()

    with st.sidebar:
        st.markdown("### Navegación")
        st.caption("GeoLab Suite · v3.0")

        actual_demo = bool(st.session_state.get("modo_demo", False))
        nuevo_modo = st.toggle(
            "Modo demostración",
            value=actual_demo,
            help="Al cambiar de modo se reinicia la sesión para no mezclar datos ficticios con datos reales.",
        )
        if nuevo_modo != actual_demo:
            st.session_state["modo_demo"] = nuevo_modo
            cambiar_modo()
            st.rerun()
        pagina = st.radio(
            "Ensayo o sección",
            list(PAGINAS),
            key="pagina_actual",
            label_visibility="collapsed",
        )
        st.divider()
        st.button(
            "Reiniciar datos de la sesión",
            on_click=reiniciar_sesion,
            width="stretch",
            help="Borra resultados, gráficas e informe generado. No afecta archivos del usuario.",
        )
        st.divider()
        st.caption(
            "Cálculos con validación de rango y trazabilidad por sesión. "
            "No se envían datos a servicios externos."
        )

    mostrar_mensaje_global()
    PAGINAS[pagina]()


if __name__ == "__main__":
    main()
