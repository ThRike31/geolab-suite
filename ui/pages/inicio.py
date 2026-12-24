"""Página de inicio y estado de la sesión."""

from __future__ import annotations

import streamlit as st

from services.reportes import ENSAYOS, ENSAYOS_ACADEMICOS, estado_resultado
from ui import componentes as c
from ui.perfil import perfil_academico


def render() -> None:
    c.aviso_demo()
    st.subheader("Estado de la sesión")
    st.caption(
        f"Muestra activa: {st.session_state.muestra or 'Registre un código en la barra lateral'}"
    )
    resultados = st.session_state.get("resultados", {})
    ensayos = ENSAYOS_ACADEMICOS if perfil_academico() else ENSAYOS
    procesados = [d for d in ensayos if d.clave in resultados]
    pendientes = [d for d in ensayos if d.clave not in resultados]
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
                st.markdown(
                    f"- {definicion.titulo} · {estado_resultado(resultados[definicion.clave])}"
                )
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
        "1. Registre el código de la muestra en la barra lateral.\n"
        "2. Procese humedad, granulometría, Atterberg y gravedad específica.\n"
        "3. Clasifique la muestra mediante SUCS y AASHTO.\n"
        "4. Revise los estados y genere el informe PDF."
    )
    st.info(
        "Esta aplicación no reemplaza el juicio de un ingeniero competente ni la verificación "
        "del procedimiento de laboratorio. Los resultados son trazables a los datos de la sesión."
    )
