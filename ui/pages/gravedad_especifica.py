"""Página de gravedad específica de sólidos por picnómetro."""

from __future__ import annotations

import streamlit as st

from core.gravedad_especifica import FUENTE_DENSIDAD_AGUA, calcular_gravedad_especifica
from ui import componentes as c
from ui.pages import _comun as common
from ui.state import firma_datos, guardar_resultado, invalidar, resultado_vigente
from utils.excepciones import GeoLabError
from utils.formato import decimal_visible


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
        "Use Mfw calibrada a la misma temperatura que la pesada Mfws. "
        "La densidad del agua se interpola entre 4 °C y 40 °C. Se rechazan masas no positivas, "
        "temperaturas fuera de ese intervalo y denominadores no positivos. Como control interno, "
        "Gs(20 °C) debe quedar en el intervalo abierto 1,5–4,0."
    )

    demo = common.demo.gravedad_especifica()
    campos = (
        ("masa_suelo_seco", "Masa de suelo seco Ms (g)"),
        ("masa_picnometro_agua", "Masa picnómetro + agua Mfw (g)"),
        ("masa_picnometro_agua_suelo", "Masa picnómetro + agua + suelo Mfws (g)"),
    )
    datos = [
        common.campo(
            st.number_input,
            etiqueta,
            f"gs_{nombre}",
            "gravedad_especifica",
            min_value=0.0,
            value=common.demo_o(demo[nombre], None),
            step=0.01,
            format="%.2f",
        )
        for nombre, etiqueta in campos
    ]
    temperatura = common.campo(
        st.number_input,
        "Temperatura del ensayo (°C)",
        "gs_temperatura",
        "gravedad_especifica",
        min_value=4.0,
        max_value=40.0,
        value=common.demo_o(demo["temperatura"], None),
        step=0.1,
    )
    firma_actual = firma_datos(datos, temperatura)
    resultado = resultado_vigente("gravedad_especifica", firma_actual)

    if c.boton_calcular("Calcular gravedad específica", key="btn_gs"):
        try:
            resultado = calcular_gravedad_especifica(*datos, temperatura)
            if not resultado.valido:
                invalidar("gravedad_especifica")
                st.error(resultado.motivo or "El resultado de Gs no es físicamente válido.")
                resultado = None
            else:
                entradas = [["Medición", "Valor"]]
                entradas.extend(
                    [etiqueta, valor] for (_, etiqueta), valor in zip(campos, datos, strict=True)
                )
                entradas.append(["Temperatura del ensayo (°C)", temperatura])
                guardar_resultado(
                    "gravedad_especifica", resultado, firma=firma_actual, entradas=entradas
                )
                st.success("Gravedad específica calculada y guardada para esta sesión.")
        except GeoLabError as exc:
            invalidar("gravedad_especifica")
            c.error_calculo(exc)
            resultado = None

    if resultado is not None:
        c.estado_ensayo("gravedad_especifica")
        c.metrica_fila(
            [
                ("Gs a T del ensayo", decimal_visible(resultado.gs_ensayo, 3)),
                ("Gs corregido a 20 °C", decimal_visible(resultado.gs_20c, 3)),
                ("Factor K", f"{resultado.factor_k:.5f}"),
                ("ρw a T", f"{resultado.densidad_agua_g_cm3:.5f} g/cm³"),
            ]
        )
        c.advertencias(resultado.advertencias)
        st.caption(
            f"Temperatura del ensayo: {resultado.temperatura_c:.1f} °C. "
            f"Densidad de referencia: {FUENTE_DENSIDAD_AGUA}."
        )
    else:
        c.estado_ensayo("gravedad_especifica")
