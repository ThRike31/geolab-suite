"""Página del ensayo de corte directo."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.corte_directo import calcular_corte_directo
from services.graficas import grafica_corte_directo
from ui import componentes as c
from ui.pages import _comun as common
from ui.state import clave_widget, firma_datos, guardar_resultado, invalidar, resultado_vigente
from utils.excepciones import GeoLabError


def render() -> None:
    c.titulo_pagina(
        "Corte directo",
        "Envolvente de Mohr–Coulomb a partir de especímenes sometidos a distintos esfuerzos normales.",
        "ASTM D3080 · NTP 339.171",
    )
    c.aviso_demo()
    common.nota_metodo(
        "Se requieren al menos tres especímenes con esfuerzos normales distintos. "
        "Se ajusta τ = c + σn·tan(φ). La cohesión negativa **no se recorta a cero**: "
        "se informa y el resultado se marca como no válido."
    )

    tipo = st.radio(
        "Condición del ensayo",
        ["Consolidado Drenado (CD)", "No Consolidado No Drenado (UU)"],
        horizontal=True,
        key=clave_widget("cd_tipo"),
        on_change=lambda: invalidar("corte_directo"),
    )
    area = st.number_input(
        "Área de la muestra (cm²)",
        min_value=1.0,
        value=float(common.demo_o(36.0, 36.0)),
        step=0.1,
        key=clave_widget("cd_area"),
        on_change=lambda: invalidar("corte_directo"),
        help="Área transversal de los especímenes. Si difieren, use una fila por espécimen.",
    )
    columnas = ["Espécimen", "Esfuerzo normal σn (kg/cm²)", "Fuerza cortante máxima (kg)"]
    df = common.editor(
        "corte_directo",
        columnas,
        common.demo.corte_directo(),
        invalidar_claves=("corte_directo",),
    )
    datos = common.filas(df)
    firma_actual = firma_datos(datos, area, tipo)
    resultado = resultado_vigente("corte_directo", firma_actual)

    if c.boton_calcular("Calcular parámetros de resistencia", key="btn_cd"):
        try:
            if len(datos) < 3:
                st.error("Se requieren al menos tres especímenes.")
                invalidar("corte_directo")
                resultado = None
            else:
                identificaciones = [fila[0] for fila in datos]
                sigma = [fila[1] for fila in datos]
                fuerzas = [fila[2] for fila in datos]
                resultado = calcular_corte_directo(
                    sigma,
                    fuerzas,
                    area_cm2=area,
                    identificaciones=identificaciones,
                )
                if not resultado.valido:
                    invalidar("corte_directo")
                    st.error(resultado.motivo or "El resultado de corte directo no es válido.")
                    resultado = None
                else:
                    figura = grafica_corte_directo(resultado)
                    guardar_resultado("corte_directo", resultado, figura=figura, firma=firma_actual)
                    st.success("Parámetros de corte calculados y guardados.")
        except GeoLabError as exc:
            invalidar("corte_directo")
            c.error_calculo(exc)
            resultado = None

    if resultado is not None:
        c.estado_ensayo("corte_directo")
        c.metrica_fila(
            [
                ("Cohesión c", f"{resultado.cohesion_kg_cm2:.3f} kg/cm²"),
                ("Ángulo φ", f"{resultado.phi_grados:.1f}°"),
                ("tan φ", f"{resultado.tan_phi:.4f}"),
                ("R²", f"{resultado.r2:.4f}"),
            ]
        )
        c.tabla(
            pd.DataFrame(
                [
                    {
                        "Espécimen": p.identificacion,
                        "σn (kg/cm²)": round(p.esfuerzo_normal_kg_cm2, 3),
                        "Fuerza (kg)": round(p.fuerza_cortante_kg, 2),
                        "Área (cm²)": round(p.area_cm2, 2),
                        "τ (kg/cm²)": round(p.esfuerzo_cortante_kg_cm2, 3),
                    }
                    for p in resultado.puntos
                ]
            )
        )
        c.mostrar_figura(st.session_state.graficas.get("corte_directo"))
        c.advertencias(resultado.advertencias)
    else:
        c.estado_ensayo("corte_directo")
