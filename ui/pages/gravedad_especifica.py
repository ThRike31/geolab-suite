"""Página de gravedad específica de sólidos por picnómetro."""

from __future__ import annotations

import streamlit as st

from core.gravedad_especifica import calcular_gravedad_especifica
from ui import componentes as c
from ui.pages import _comun as common
from ui.state import clave_widget, firma_datos, guardar_resultado, invalidar, resultado_vigente
from utils.excepciones import GeoLabError


def render() -> None:
    c.titulo_pagina(
        "Gravedad específica de sólidos",
        "Método del picnómetro con corrección de la densidad del agua a 20 °C.",
        "ASTM D854 · NTP 339.131",
    )
    c.aviso_demo()
    common.nota_metodo(
        "**Fórmula:** Gs(T) = Ms / (Ms + Mfw − Mfws); Gs(20 °C) = Gs(T) · K(T), "
        "con K(T) = ρw(T) / ρw(20 °C).\n\n"
        "La densidad del agua se interpola entre 4 °C y 40 °C. Se rechazan masas no positivas, "
        "temperaturas fuera de ese intervalo y denominadores no positivos. El resultado se marca "
        "no válido si Gs(20 °C) queda fuera de 1.5–4.0."
    )

    demo = common.demo.gravedad_especifica()
    datos = {
        "masa_suelo_seco": st.number_input(
            "Masa de suelo seco Ms (g)",
            min_value=0.0,
            value=float(common.demo_o(demo["masa_suelo_seco"], 0.0)),
            step=0.01,
            key=clave_widget("gs_ms"),
            on_change=lambda: invalidar("gravedad_especifica"),
        ),
        "masa_picnometro_agua": st.number_input(
            "Masa picnómetro + agua Mfw (g)",
            min_value=0.0,
            value=float(common.demo_o(demo["masa_picnometro_agua"], 0.0)),
            step=0.01,
            key=clave_widget("gs_mfw"),
            on_change=lambda: invalidar("gravedad_especifica"),
        ),
        "masa_picnometro_agua_suelo": st.number_input(
            "Masa picnómetro + agua + suelo Mfws (g)",
            min_value=0.0,
            value=float(common.demo_o(demo["masa_picnometro_agua_suelo"], 0.0)),
            step=0.01,
            key=clave_widget("gs_mfws"),
            on_change=lambda: invalidar("gravedad_especifica"),
        ),
        "temperatura": st.number_input(
            "Temperatura del ensayo (°C)",
            min_value=4.0,
            max_value=40.0,
            value=float(common.demo_o(demo["temperatura"], 20.0)),
            step=0.1,
            key=clave_widget("gs_temp"),
            on_change=lambda: invalidar("gravedad_especifica"),
        ),
    }
    firma_actual = firma_datos(
        datos["masa_suelo_seco"],
        datos["masa_picnometro_agua"],
        datos["masa_picnometro_agua_suelo"],
        datos["temperatura"],
    )
    resultado = resultado_vigente("gravedad_especifica", firma_actual)

    if c.boton_calcular("Calcular gravedad específica", key="btn_gs"):
        try:
            resultado = calcular_gravedad_especifica(
                datos["masa_suelo_seco"],
                datos["masa_picnometro_agua"],
                datos["masa_picnometro_agua_suelo"],
                datos["temperatura"],
            )
            if not resultado.valido:
                invalidar("gravedad_especifica")
                st.error(resultado.motivo or "El resultado de Gs no es físicamente válido.")
                resultado = None
            else:
                guardar_resultado("gravedad_especifica", resultado, firma=firma_actual)
                st.success("Gravedad específica calculada y guardada para esta sesión.")
        except GeoLabError as exc:
            invalidar("gravedad_especifica")
            c.error_calculo(exc)
            resultado = None

    if resultado is not None:
        c.estado_ensayo("gravedad_especifica")
        c.metrica_fila(
            [
                ("Gs a T del ensayo", f"{resultado.gs_ensayo:.3f}"),
                ("Gs corregido a 20 °C", f"{resultado.gs_20c:.3f}"),
                ("Factor K", f"{resultado.factor_k:.5f}"),
                ("ρw a T", f"{resultado.densidad_agua_g_cm3:.5f} g/cm³"),
            ]
        )
        c.advertencias(resultado.advertencias)
        st.caption(
            f"Temperatura del ensayo: {resultado.temperatura_c:.1f} °C. "
            "La corrección se aplica a 20 °C con la tabla de densidad del agua incluida."
        )
    else:
        c.estado_ensayo("gravedad_especifica")
