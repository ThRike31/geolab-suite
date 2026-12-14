"""Página de inicio y estado de la sesión."""

from __future__ import annotations

import streamlit as st

from services.reportes import ENSAYOS
from ui import componentes as c


def render() -> None:
    c.aviso_demo()
    st.subheader("Estado de la sesión")
    resultados = st.session_state.get("resultados", {})
    procesados = [d for d in ENSAYOS if d.clave in resultados]
    pendientes = [d for d in ENSAYOS if d.clave not in resultados]
    c.metrica_fila(
        [
            ("Ensayos procesados", str(len(procesados))),
            ("Ensayos pendientes", str(len(pendientes))),
            ("Modo de datos", "Demostración" if st.session_state.get("modo_demo") else "Real"),
        ]
    )

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("#### Ensayos con resultado vigente")
        if procesados:
            for definicion in procesados:
                st.markdown(f"- {definicion.titulo}")
        else:
            st.caption("Todavía no hay resultados. Comience por un ensayo en la barra lateral.")
    with col2:
        st.markdown("#### Pendientes")
        if pendientes:
            for definicion in pendientes:
                st.markdown(f"- {definicion.titulo}")
        else:
            st.caption("Todos los ensayos registrados en esta versión tienen resultado.")

    st.divider()
    st.subheader("Flujo recomendado")
    st.markdown(
        "1. Registre la granulometría y los límites de consistencia.\n"
        "2. Clasifique el suelo (SUCS/AASHTO); la clasificación se invalida si cambian sus datos fuente.\n"
        "3. Procese compactación, CBR, corte directo, compresión, consolidación y densidad de campo.\n"
        "4. Genere el informe PDF desde la página **Informe**; el archivo se construye en memoria y no se guarda en el servidor."
    )
    st.info(
        "Esta aplicación no reemplaza el juicio de un ingeniero competente ni la verificación "
        "del procedimiento de laboratorio. Los resultados son trazables a los datos de la sesión."
    )
