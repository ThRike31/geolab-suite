"""Página de compresión simple no confinada."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.compresion import calcular_compresion
from services.graficas import grafica_compresion
from ui import componentes as c
from ui.pages import _comun as common
from ui.state import clave_widget, firma_datos, guardar_resultado, invalidar, resultado_vigente
from utils.excepciones import GeoLabError


def render() -> None:
    c.titulo_pagina(
        "Compresión no confinada",
        "Resistencia máxima qu, deformación de falla y estimación de cohesión no drenada cu = qu/2.",
        "ASTM D2166 · NTP 339.167",
    )
    c.aviso_demo()
    common.nota_metodo(
        "El área se corrige por deformación: A = A0/(1 − ε). Se rechazan deformaciones "
        "que alcancen la altura inicial. Si no se observa una caída después del máximo, "
        "se advierte que la falla no está claramente definida."
    )

    col1, col2 = st.columns(2)
    with col1:
        diametro = st.number_input(
            "Diámetro inicial (cm)",
            min_value=0.1,
            value=float(common.demo_o(3.6, 3.6)),
            step=0.01,
            key=clave_widget("comp_diam"),
            on_change=lambda: invalidar("compresion"),
        )
    with col2:
        altura = st.number_input(
            "Altura inicial (cm)",
            min_value=0.1,
            value=float(common.demo_o(7.2, 7.2)),
            step=0.01,
            key=clave_widget("comp_altura"),
            on_change=lambda: invalidar("compresion"),
        )

    df = common.editor(
        "compresion",
        ["Deformación Δ (mm)", "Carga P (kg)"],
        common.demo.compresion(),
        invalidar_claves=("compresion",),
    )
    datos = [
        fila
        for fila in common.filas(df)
        if len(fila) >= 2 and not common.es_vacio(fila[0]) and not common.es_vacio(fila[1])
    ]
    firma_actual = firma_datos(datos, diametro, altura)
    resultado = resultado_vigente("compresion", firma_actual)

    if c.boton_calcular("Calcular compresión", key="btn_comp"):
        try:
            if len(datos) < 3:
                st.error("Registre al menos tres puntos de carga–deformación.")
                invalidar("compresion")
                resultado = None
            else:
                resultado = calcular_compresion(
                    diametro,
                    altura,
                    [fila[0] for fila in datos],
                    [fila[1] for fila in datos],
                )
                figura = grafica_compresion(resultado)
                guardar_resultado("compresion", resultado, figura=figura, firma=firma_actual)
                st.success("Compresión calculada y guardada.")
        except GeoLabError as exc:
            invalidar("compresion")
            c.error_calculo(exc)
            resultado = None

    if resultado is not None:
        c.estado_ensayo("compresion")
        c.metrica_fila(
            [
                ("qu", f"{resultado.qu_kg_cm2:.3f} kg/cm²"),
                ("cu = qu/2", f"{resultado.cu_kg_cm2:.3f} kg/cm²"),
                ("ε falla", f"{resultado.deformacion_falla_pct:.2f} %"),
                ("Consistencia", resultado.consistencia),
            ]
        )
        c.mostrar_figura(st.session_state.graficas.get("compresion"))
        c.advertencias(resultado.advertencias)
        with st.expander("Curva procesada"):
            c.tabla(
                pd.DataFrame(
                    [
                        {
                            "Δ (mm)": round(p.deformacion_mm, 3),
                            "ε (%)": round(p.deformacion_unitaria_pct, 3),
                            "P (kg)": round(p.carga_kg, 3),
                            "Área corregida (cm²)": round(p.area_corregida_cm2, 4),
                            "σ (kg/cm²)": round(p.esfuerzo_kg_cm2, 4),
                        }
                        for p in resultado.puntos
                    ]
                )
            )
    else:
        c.estado_ensayo("compresion")
