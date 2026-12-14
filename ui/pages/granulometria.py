"""Página de análisis granulométrico."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.granulometria import calcular_granulometria
from services.graficas import grafica_granulometria
from ui import componentes as c
from ui.pages import _comun as common
from ui.state import clave_widget, firma_datos, guardar_resultado, invalidar, resultado_vigente
from utils.excepciones import GeoLabError


def _fmt(valor: float | None, decimales: int = 2, sufijo: str = "") -> str:
    return "No determinable" if valor is None else f"{valor:.{decimales}f}{sufijo}"


def render() -> None:
    c.titulo_pagina(
        "Análisis granulométrico",
        "Curva de distribución por tamizado. La interpolación es semilogarítmica y no extrapola fuera de los tamices ensayados.",
        "ASTM D6913 · NTP 339.128",
    )
    c.aviso_demo()
    common.nota_metodo(
        "**Balance de masas:** la suma de retenidos no puede superar la masa seca inicial.\n\n"
        "**D10, D30 y D60:** se interpolan linealmente contra log10(abertura). Si el porcentaje "
        "objetivo no está dentro del rango medido, el diámetro se reporta como no determinable. "
        "**Cu = D60/D10** y **Cc = D30²/(D10·D60)**."
    )

    total = st.number_input(
        "Masa seca total inicial (g)",
        min_value=0.0,
        value=float(common.demo_o(1000.0, 0.0)),
        step=10.0,
        key=clave_widget("gran_total"),
        help="Masa seca antes del tamizado. Debe ser mayor que cero.",
        on_change=lambda: invalidar("granulometria", "sucs", "aashto"),
    )
    columnas = ["Tamiz", "Abertura (mm)", "Peso retenido (g)"]
    df = common.editor(
        "granulometria",
        columnas,
        common.demo.granulometria(),
        altura=360,
        invalidar_claves=("granulometria", "sucs", "aashto"),
    )
    filas = common.filas(df)
    firma_actual = firma_datos(filas, total)
    resultado = resultado_vigente("granulometria", firma_actual)

    if c.boton_calcular("Calcular granulometría", key="btn_gran"):
        try:
            resultado = calcular_granulometria(total, filas)
            figura = grafica_granulometria(resultado)
            guardar_resultado("granulometria", resultado, figura=figura, firma=firma_actual)
            st.success("Granulometría calculada y guardada.")
        except GeoLabError as exc:
            c.error_calculo(exc)
            resultado = None

    if resultado is not None:
        c.estado_ensayo("granulometria")
        c.metrica_fila(
            [
                ("Grava", _fmt(resultado.grava_pct, 1, " %")),
                ("Arena", _fmt(resultado.arena_pct, 1, " %")),
                ("Finos", _fmt(resultado.finos_pct, 1, " %")),
                ("Cu", _fmt(resultado.cu, 2)),
                ("Cc", _fmt(resultado.cc, 2)),
            ]
        )
        c.metrica_fila(
            [
                ("D10", _fmt(resultado.d10, 4, " mm")),
                ("D30", _fmt(resultado.d30, 4, " mm")),
                ("D60", _fmt(resultado.d60, 4, " mm")),
                ("Pasa N° 4", _fmt(resultado.pasa_n4, 1, " %")),
                ("Pasa N° 200", _fmt(resultado.pasa_n200, 1, " %")),
            ]
        )
        tabla = pd.DataFrame(
            [
                {
                    "Tamiz": p.tamiz,
                    "Abertura (mm)": p.abertura_mm,
                    "Retenido (g)": round(p.peso_retenido_g, 2),
                    "Retenido (%)": round(p.pct_retenido, 2),
                    "Acumulado (%)": round(p.pct_retenido_acumulado, 2),
                    "Pasa (%)": round(p.pct_pasa, 2),
                }
                for p in resultado.puntos
            ]
        )
        c.tabla(tabla)
        c.mostrar_figura(
            st.session_state.graficas.get("granulometria"),
            "Curva granulométrica generada a partir de los tamices registrados.",
        )
        c.advertencias(resultado.advertencias)
        st.caption(
            f"Masa retenida acumulada: {resultado.suma_retenida_g:.2f} g · "
            f"Material bajo N° 200 / fondo: {resultado.masa_pan_g:.2f} g."
        )
    else:
        c.estado_ensayo("granulometria")
