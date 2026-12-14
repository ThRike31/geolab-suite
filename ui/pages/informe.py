"""Página de generación del informe PDF en memoria."""

from __future__ import annotations

from datetime import datetime

import streamlit as st

from services.reportes import ENSAYOS, MetadatosInforme, generar_informe_pdf, nombre_informe
from ui import componentes as c
from ui.pages import _comun as common
from ui.state import clave_widget
from utils.excepciones import GeoLabError


def render() -> None:
    c.titulo_pagina(
        "Informe geotécnico",
        "El PDF se construye en memoria para esta sesión. No se escribe en el servidor ni se comparte entre usuarios.",
        "ReportLab · PDF en memoria",
    )
    c.aviso_demo()
    resultados = st.session_state.get("resultados", {})
    procesados = [d for d in ENSAYOS if d.clave in resultados]
    pendientes = [d for d in ENSAYOS if d.clave not in resultados]

    c.metrica_fila(
        [
            ("Resultados incluidos", str(len(procesados))),
            ("Pendientes declarados", str(len(pendientes))),
            ("Modo", "Demostración" if st.session_state.get("modo_demo") else "Real"),
        ]
    )
    if pendientes:
        st.caption("Se declararán como pendientes: " + ", ".join(d.titulo for d in pendientes))
    if not procesados:
        st.warning(
            "No hay ensayos procesados. El informe se puede generar como constancia de estado, "
            "pero no contendrá resultados técnicos."
        )

    demo = common.demo.metadatos_informe() if st.session_state.get("modo_demo") else {}

    with st.form("form_informe", border=True):
        st.subheader("Datos de portada y muestra")
        col1, col2 = st.columns(2)
        with col1:
            proyecto = st.text_input(
                "Proyecto",
                value=str(demo.get("proyecto", "")),
                key=clave_widget("inf_proyecto"),
                max_chars=300,
            )
            solicitante = st.text_input(
                "Solicitante / cliente",
                value=str(demo.get("solicitante", "")),
                key=clave_widget("inf_solicitante"),
                max_chars=200,
            )
            ubicacion = st.text_input(
                "Ubicación",
                value=str(demo.get("ubicacion", "")),
                key=clave_widget("inf_ubicacion"),
                max_chars=300,
            )
            responsable = st.text_input(
                "Ingeniero responsable",
                value=str(demo.get("responsable", "")),
                key=clave_widget("inf_responsable"),
                max_chars=200,
            )
        with col2:
            muestra = st.text_input(
                "Muestra",
                value=str(demo.get("muestra", "")),
                key=clave_widget("inf_muestra"),
                max_chars=100,
            )
            calicata = st.text_input(
                "Calicata / sondeo",
                value=str(demo.get("calicata", "")),
                key=clave_widget("inf_calicata"),
                max_chars=100,
            )
            profundidad = st.text_input(
                "Profundidad",
                value=str(demo.get("profundidad", "")),
                key=clave_widget("inf_profundidad"),
                max_chars=100,
            )
            fecha_ensayo = st.text_input(
                "Fecha de ensayo",
                value=str(demo.get("fecha_ensayo", datetime.now().strftime("%Y-%m-%d"))),
                key=clave_widget("inf_fecha"),
                max_chars=50,
            )
        observaciones = st.text_area(
            "Observaciones y recomendaciones del profesional responsable",
            value=str(demo.get("observaciones", "")),
            key=clave_widget("inf_observaciones"),
            max_chars=8000,
            height=150,
            help="Este texto se incorpora tal cual, escapado, en la sección de observaciones. No lo genera el software.",
        )
        generar = st.form_submit_button("Generar informe PDF", type="primary")

    if generar:
        metadatos = MetadatosInforme(
            proyecto=proyecto.strip(),
            solicitante=solicitante.strip(),
            ubicacion=ubicacion.strip(),
            responsable=responsable.strip(),
            muestra=muestra.strip(),
            calicata=calicata.strip(),
            profundidad=profundidad.strip(),
            fecha_ensayo=fecha_ensayo.strip(),
            observaciones=observaciones.strip(),
            modo_demo=bool(st.session_state.get("modo_demo")),
        )
        try:
            with st.spinner("Construyendo el PDF en memoria…"):
                pdf = generar_informe_pdf(
                    metadatos,
                    st.session_state.resultados,
                    st.session_state.graficas,
                )
            st.session_state.informe_bytes = pdf
            st.session_state.informe_nombre = nombre_informe(metadatos)
            st.session_state.informe_generado = (
                datetime.now().astimezone().isoformat(timespec="seconds")
            )
            st.success("Informe generado. Use el botón de descarga; no se almacenó en disco.")
        except GeoLabError as exc:
            c.error_calculo(exc)
            st.session_state.informe_bytes = None
            st.session_state.informe_nombre = None

    pdf = st.session_state.get("informe_bytes")
    if pdf:
        st.download_button(
            "Descargar informe PDF",
            data=pdf,
            file_name=st.session_state.get("informe_nombre") or "GeoLab_informe.pdf",
            mime="application/pdf",
            type="primary",
        )
        st.caption(
            f"Informe generado: {st.session_state.get('informe_generado', '')} · "
            f"{len(pdf) / 1024:.1f} kB. El archivo es único para esta descarga."
        )
        st.info(
            "Las conclusiones automáticas son descriptivas. Las observaciones profesionales y "
            "la firma son responsabilidad del profesional que suscribe el informe."
        )
    else:
        st.caption("Aún no se ha generado un informe en esta sesión.")
