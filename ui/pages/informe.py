"""Página de generación del informe PDF en memoria."""

from __future__ import annotations

from datetime import date, datetime

import streamlit as st

from services.reportes import (
    ENSAYOS,
    ENSAYOS_ACADEMICOS,
    MetadatosInforme,
    estado_resultado,
    generar_informe_pdf,
    nombre_informe,
)
from ui import componentes as c
from ui.pages import _comun as common
from ui.perfil import perfil_academico
from ui.state import invalidar
from utils.excepciones import GeoLabError


def render() -> None:
    c.titulo_pagina(
        "Informe técnico de ensayos",
        "Compruebe los resultados y descargue el PDF de la muestra activa.",
        "ReportLab · PDF en memoria",
    )
    c.aviso_demo()
    estado = st.session_state
    ensayos = ENSAYOS_ACADEMICOS if perfil_academico() else ENSAYOS
    resultados = {
        d.clave: estado.resultados[d.clave] for d in ensayos if d.clave in estado.resultados
    }
    st.table(
        [
            {
                "Ensayo o clasificación": d.titulo,
                "Estado": estado_resultado(resultados.get(d.clave)),
            }
            for d in ensayos
        ]
    )
    if not resultados:
        st.info("Calcule al menos un ensayo o clasificación para generar el informe.")

    demo = common.demo.metadatos_informe() if estado.modo_demo else {}
    st.subheader("Datos de portada")
    st.caption(f"Muestra activa: {estado.muestra}")
    col1, col2 = st.columns(2)
    datos = {}
    for columna, campos in (
        (
            col1,
            (
                ("proyecto", "Proyecto o trabajo de investigación", 300),
                ("solicitante", "Curso o solicitante", 200),
                ("ubicacion", "Ubicación", 300),
                ("responsable", "Elaborado por", 200),
            ),
        ),
        (
            col2,
            (
                ("calicata", "Calicata / sondeo", 100),
                ("profundidad", "Profundidad", 100),
                ("fecha_ensayo", "Fecha de ensayo", 50),
            ),
        ),
    ):
        with columna:
            for clave, etiqueta, maximo in campos:
                inicial = date.today().isoformat() if clave == "fecha_ensayo" else ""
                datos[clave] = common.campo(
                    st.text_input,
                    etiqueta,
                    f"inf_{clave}",
                    value=demo.get(clave, inicial),
                    max_chars=maximo,
                ).strip()
    observaciones = common.campo(
        st.text_area,
        "Observaciones del responsable",
        "inf_observaciones",
        value=demo.get("observaciones", ""),
        max_chars=8000,
        height=150,
    )
    if st.button("Generar informe PDF", key="btn_informe", type="primary", disabled=not resultados):
        metadatos = MetadatosInforme(
            **datos,
            muestra=estado.muestra,
            observaciones=observaciones.strip(),
            modo_demo=estado.modo_demo,
        )
        entradas = {
            clave: tabla
            for clave in resultados
            if (tabla := estado.meta_resultados.get(clave, {}).get("entradas")) is not None
        }
        try:
            with st.spinner("Construyendo el PDF en memoria…"):
                estado.informe_bytes = generar_informe_pdf(
                    metadatos,
                    resultados,
                    estado.graficas,
                    ensayos=ensayos,
                    entradas=entradas,
                )
            estado.informe_nombre = nombre_informe(metadatos)
            estado.informe_generado = datetime.now().astimezone().isoformat(timespec="seconds")
            st.success("Informe generado.")
        except GeoLabError as exc:
            invalidar()
            c.error_calculo(exc)

    if estado.informe_bytes:
        st.download_button(
            "Descargar informe PDF",
            estado.informe_bytes,
            file_name=estado.informe_nombre,
            mime="application/pdf",
            type="primary",
        )
        st.caption(
            f"Informe generado: {estado.informe_generado} · {len(estado.informe_bytes) / 1024:.1f} kB"
        )
