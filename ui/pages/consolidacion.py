"""Página de consolidación unidimensional."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.consolidacion import calcular_consolidacion
from services.graficas import grafica_consolidacion
from ui import componentes as c
from ui.pages import _comun as common
from ui.state import clave_widget, firma_datos, guardar_resultado, invalidar, resultado_vigente
from utils.excepciones import GeoLabError


def render() -> None:
    c.titulo_pagina(
        "Consolidación unidimensional",
        "Curva e–log σ', índice de compresión Cc y índice de descarga Cs.",
        "ASTM D2435 · NTP 339.154",
    )
    c.aviso_demo()
    common.nota_metodo(
        "La relación de vacíos se calcula como e = e0 − (Δh/H0)(1 + e0). "
        "Cc se obtiene de los dos últimos puntos de la rama de carga. Cs solo se calcula "
        "si existen al menos dos puntos de descarga válidos; **si no hay descarga, Cs se "
        "reporta como no determinable y no se estima con Cc/5**."
    )

    col1, col2 = st.columns(2)
    with col1:
        h0 = st.number_input(
            "Altura inicial del espécimen H0 (mm)",
            min_value=0.1,
            value=float(common.demo_o(20.0, 20.0)),
            step=0.1,
            key=clave_widget("cons_h0"),
            on_change=lambda: invalidar("consolidacion"),
        )
    with col2:
        e0 = st.number_input(
            "Relación de vacíos inicial e0",
            min_value=0.1,
            max_value=5.0,
            value=float(common.demo_o(0.85, 0.85)),
            step=0.01,
            key=clave_widget("cons_e0"),
            on_change=lambda: invalidar("consolidacion"),
        )

    df = common.editor(
        "consolidacion",
        ["Presión σ (kg/cm²)", "Deformación Δh (mm)", "Fase"],
        common.demo.consolidacion(),
        invalidar_claves=("consolidacion",),
    )
    datos = [
        fila
        for fila in common.filas(df)
        if len(fila) >= 3 and not any(common.es_vacio(v) for v in fila[:3])
    ]
    firma_actual = firma_datos(datos, h0, e0)
    resultado = resultado_vigente("consolidacion", firma_actual)

    if c.boton_calcular("Procesar consolidación", key="btn_cons"):
        try:
            if len(datos) < 2:
                st.error("Registre al menos dos escalones de consolidación.")
                invalidar("consolidacion")
                resultado = None
            else:
                resultado = calcular_consolidacion(
                    h0,
                    e0,
                    [fila[0] for fila in datos],
                    [fila[1] for fila in datos],
                    [fila[2] for fila in datos],
                )
                figura = grafica_consolidacion(resultado)
                guardar_resultado("consolidacion", resultado, figura=figura, firma=firma_actual)
                st.success("Consolidación procesada y guardada.")
        except GeoLabError as exc:
            invalidar("consolidacion")
            c.error_calculo(exc)
            resultado = None

    if resultado is not None:
        c.estado_ensayo("consolidacion")
        c.metrica_fila(
            [
                ("Cc", f"{resultado.cc:.4f}"),
                ("Cs", "No determinable" if resultado.cs is None else f"{resultado.cs:.4f}"),
                ("e0", f"{resultado.e0:.3f}"),
                ("Compresibilidad", resultado.compresibilidad),
            ]
        )
        c.tabla(
            pd.DataFrame(
                [
                    {
                        "Presión σ (kg/cm²)": p.presion_kg_cm2,
                        "Δh (mm)": round(p.deformacion_mm, 3),
                        "e": round(p.relacion_vacios, 4),
                        "Fase": p.fase,
                    }
                    for p in resultado.puntos
                ]
            )
        )
        c.mostrar_figura(st.session_state.graficas.get("consolidacion"))
        c.advertencias(resultado.advertencias)
    else:
        c.estado_ensayo("consolidacion")
