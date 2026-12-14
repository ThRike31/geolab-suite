"""Página de compactación Proctor."""

from __future__ import annotations

import streamlit as st

from core.proctor import calcular_proctor
from services.graficas import grafica_proctor
from ui import componentes as c
from ui.pages import _comun as common
from ui.state import clave_widget, firma_datos, guardar_resultado, invalidar, resultado_vigente
from utils.excepciones import GeoLabError


def render() -> None:
    c.titulo_pagina(
        "Compactación Proctor",
        "Curva humedad–densidad seca con ajuste parabólico, OMC, MDD y cota de saturación ZAV.",
        "ASTM D698 / D1557 · NTP 339.141 / 339.142",
    )
    c.aviso_demo()
    common.nota_metodo(
        "Se requieren al menos cuatro puntos con humedades distintas. "
        "La parábola debe abrir hacia abajo y su vértice debe quedar dentro del intervalo "
        "experimental; de lo contrario el resultado se rechaza por extrapolación. "
        "Ningún punto puede superar la curva ZAV y la MDD se contrasta con la ZAV en la OMC."
    )

    tipo = st.radio(
        "Tipo de ensayo",
        ["Proctor Estándar", "Proctor Modificado"],
        horizontal=True,
        key=clave_widget("proctor_tipo"),
        on_change=lambda: invalidar("proctor"),
    )
    gs = st.number_input(
        "Gravedad específica de sólidos Gs (para ZAV)",
        min_value=1.5,
        max_value=4.8,
        value=float(common.demo_o(2.65, 2.65)),
        step=0.01,
        key=clave_widget("proctor_gs"),
        on_change=lambda: invalidar("proctor"),
    )
    df = common.editor(
        "proctor",
        ["Humedad w (%)", "Densidad húmeda (g/cm³)"],
        common.demo.proctor(),
        invalidar_claves=("proctor",),
    )
    datos = common.filas(df)
    firma_actual = firma_datos(datos, gs, tipo)
    resultado = resultado_vigente("proctor", firma_actual)

    if c.boton_calcular("Procesar compactación", key="btn_proctor"):
        try:
            if len(datos) < 4:
                st.error("Registre al menos cuatro puntos de compactación.")
                invalidar("proctor")
                resultado = None
            else:
                humedades = [fila[0] for fila in datos]
                densidades = [fila[1] for fila in datos]
                resultado = calcular_proctor(
                    humedades,
                    densidades,
                    gravedad_especifica=gs,
                    tipo=tipo,
                )
                if not resultado.valido:
                    invalidar("proctor")
                    st.error(resultado.motivo or "El resultado Proctor no es válido.")
                    resultado = None
                else:
                    figura = grafica_proctor(resultado)
                    guardar_resultado("proctor", resultado, figura=figura, firma=firma_actual)
                    st.success("Compactación procesada y guardada.")
        except GeoLabError as exc:
            invalidar("proctor")
            c.error_calculo(exc)
            resultado = None

    if resultado is not None:
        c.estado_ensayo("proctor")
        c.metrica_fila(
            [
                ("MDD", f"{resultado.mdd_g_cm3:.3f} g/cm³"),
                ("OMC", f"{resultado.omc_pct:.1f} %"),
                ("R²", f"{resultado.r2:.4f}"),
                ("Puntos", str(len(resultado.puntos))),
            ]
        )
        c.mostrar_figura(st.session_state.graficas.get("proctor"))
        c.advertencias(resultado.advertencias)
        with st.expander("Puntos procesados"):
            st.dataframe(
                [
                    {
                        "Humedad (%)": round(p.humedad_pct, 2),
                        "Densidad húmeda (g/cm³)": round(p.densidad_humeda_g_cm3, 3),
                        "Densidad seca (g/cm³)": round(p.densidad_seca_g_cm3, 3),
                        "ZAV (g/cm³)": round(p.zav_g_cm3, 3),
                    }
                    for p in resultado.puntos
                ],
                width="stretch",
                hide_index=True,
            )
    else:
        c.estado_ensayo("proctor")
