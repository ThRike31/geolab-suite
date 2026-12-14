"""Página de contenido de humedad natural."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.humedad import calcular_humedad
from ui import componentes as c
from ui.pages import _comun as common
from ui.state import guardar_resultado, resultado_vigente
from utils.excepciones import GeoLabError


def render() -> None:
    c.titulo_pagina(
        "Contenido de humedad",
        "Humedad gravimétrica por secado en estufa. El denominador es la masa de sólidos secos.",
        "ASTM D2216 · NTP 339.127",
    )
    c.aviso_demo()
    common.nota_metodo(
        "**Fórmula:** w (%) = (M recipiente+húmedo − M recipiente+seco) / "
        "(M recipiente+seco − M recipiente) × 100.\n\n"
        "Se rechazan masas negativas, humedad negativa y denominadores no positivos. "
        "Cada fila es un espécimen independiente."
    )

    columnas = [
        "Espécimen",
        "Masa recipiente (g)",
        "Recipiente + suelo húmedo (g)",
        "Recipiente + suelo seco (g)",
    ]
    df = common.editor(
        "humedad",
        columnas,
        common.demo.humedad(),
        invalidar_claves=("humedad",),
    )
    datos = common.registros(df)
    firma_actual = common.firma(df)
    resultado = resultado_vigente("humedad", firma_actual)

    if c.boton_calcular("Calcular humedad", key="btn_humedad"):
        try:
            if not datos:
                st.error("Registre al menos un espécimen.")
            else:
                especimenes = [
                    {
                        "id": fila.get("Espécimen"),
                        "mc": fila.get("Masa recipiente (g)"),
                        "mcms": fila.get("Recipiente + suelo húmedo (g)"),
                        "mcds": fila.get("Recipiente + suelo seco (g)"),
                    }
                    for fila in datos
                ]
                resultado = calcular_humedad(especimenes)
                guardar_resultado("humedad", resultado, firma=firma_actual)
                st.success("Humedad calculada y guardada para esta sesión.")
        except GeoLabError as exc:
            c.error_calculo(exc)
            resultado = None

    if resultado is not None:
        c.estado_ensayo("humedad")
        c.metrica_fila(
            [
                ("Humedad promedio", f"{resultado.promedio_pct:.2f} %"),
                ("Desviación estándar", f"{resultado.desviacion_pct:.2f} %"),
                ("Especímenes", str(resultado.n_especimenes)),
            ]
        )
        tabla = pd.DataFrame(
            [
                {
                    "Espécimen": e.identificacion,
                    "Masa de agua (g)": round(e.masa_agua_g, 3),
                    "Masa de sólidos (g)": round(e.masa_solidos_g, 3),
                    "Humedad (%)": round(e.humedad_pct, 2),
                }
                for e in resultado.especimenes
            ]
        )
        c.tabla(tabla)
        c.advertencias(resultado.advertencias)
    else:
        c.estado_ensayo("humedad")
