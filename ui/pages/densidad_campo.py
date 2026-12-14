"""Página de densidad de campo por cono de arena."""

from __future__ import annotations

import streamlit as st

from core.densidad_campo import calcular_densidad_campo
from services.graficas import grafica_densidad_campo
from ui import componentes as c
from ui.pages import _comun as common
from ui.state import clave_widget, firma_datos, guardar_resultado, invalidar, resultado_vigente
from utils.excepciones import GeoLabError


def render() -> None:
    c.titulo_pagina(
        "Densidad de campo",
        "Método del cono de arena: volumen del hueco, densidad húmeda, densidad seca y referencia de compactación.",
        "ASTM D1556 · NTP 339.143",
    )
    c.aviso_demo()
    common.nota_metodo(
        "V = (M inicial − M final − M cono) / γ arena; γ húmeda = M suelo / V; "
        "γ seca = γ húmeda / (1 + w/100).\n\n"
        "La compactación relativa solo se calcula si se ingresa una MDD. El umbral de "
        "95 % se muestra como referencia, no como aceptación automática."
    )
    demo = common.demo.densidad_campo()
    modo_demo = bool(st.session_state.get("modo_demo", False))

    def inicial(clave: str, valor_demo: object, valor_real: object):
        return float(valor_demo) if modo_demo else float(valor_real)

    ubicacion = st.text_input(
        "Ubicación / punto",
        value=str(demo["ubicacion"]) if modo_demo else "",
        key=clave_widget("campo_ubicacion"),
        on_change=lambda: invalidar("densidad_campo"),
    )
    col1, col2 = st.columns(2)
    with col1:
        m_ini = st.number_input(
            "Masa inicial frasco + arena (g)",
            min_value=0.0,
            value=inicial("m_ini", demo["masa_inicial"], 0.0),
            step=1.0,
            key=clave_widget("campo_m_ini"),
            on_change=lambda: invalidar("densidad_campo"),
        )
        m_fin = st.number_input(
            "Masa final frasco + arena (g)",
            min_value=0.0,
            value=inicial("m_fin", demo["masa_final"], 0.0),
            step=1.0,
            key=clave_widget("campo_m_fin"),
            on_change=lambda: invalidar("densidad_campo"),
        )
        m_cono = st.number_input(
            "Masa de arena en el cono (g)",
            min_value=0.0,
            value=inicial("m_cono", demo["masa_cono"], 0.0),
            step=1.0,
            key=clave_widget("campo_m_cono"),
            on_change=lambda: invalidar("densidad_campo"),
        )
        densidad_arena = st.number_input(
            "Densidad calibrada de la arena (g/cm³)",
            min_value=0.0,
            value=inicial("densidad_arena", demo["densidad_arena"], 0.0),
            step=0.01,
            key=clave_widget("campo_densidad_arena"),
            on_change=lambda: invalidar("densidad_campo"),
        )
    with col2:
        masa_suelo = st.number_input(
            "Masa de suelo húmedo extraído (g)",
            min_value=0.0,
            value=inicial("masa_suelo", demo["masa_suelo"], 0.0),
            step=1.0,
            key=clave_widget("campo_masa_suelo"),
            on_change=lambda: invalidar("densidad_campo"),
        )
        humedad = st.number_input(
            "Humedad de campo (%)",
            min_value=0.0,
            max_value=100.0,
            value=inicial("humedad", demo["humedad"], 0.0),
            step=0.1,
            key=clave_widget("campo_humedad"),
            on_change=lambda: invalidar("densidad_campo"),
        )
        mdd = st.number_input(
            "MDD de referencia (g/cm³) — opcional",
            min_value=0.0,
            value=inicial("mdd", demo["mdd"], 0.0),
            step=0.01,
            key=clave_widget("campo_mdd"),
            on_change=lambda: invalidar("densidad_campo"),
            help="Déjela en cero si no dispone de una MDD de laboratorio.",
        )

    firma_actual = firma_datos(
        m_ini, m_fin, m_cono, densidad_arena, masa_suelo, humedad, mdd, ubicacion
    )
    resultado = resultado_vigente("densidad_campo", firma_actual)

    if c.boton_calcular("Calcular densidad de campo", key="btn_campo"):
        try:
            resultado = calcular_densidad_campo(
                m_ini,
                m_fin,
                m_cono,
                densidad_arena,
                masa_suelo,
                humedad,
                mdd_g_cm3=mdd if mdd > 0 else None,
                ubicacion=ubicacion,
            )
            figura = grafica_densidad_campo(resultado)
            guardar_resultado("densidad_campo", resultado, figura=figura, firma=firma_actual)
            st.success("Densidad de campo calculada y guardada.")
        except GeoLabError as exc:
            invalidar("densidad_campo")
            c.error_calculo(exc)
            resultado = None

    if resultado is not None:
        c.estado_ensayo("densidad_campo")
        c.metrica_fila(
            [
                ("Densidad húmeda", f"{resultado.densidad_humeda_g_cm3:.3f} g/cm³"),
                ("Densidad seca", f"{resultado.densidad_seca_g_cm3:.3f} g/cm³"),
                ("Volumen del hueco", f"{resultado.volumen_hueco_cm3:.1f} cm³"),
                ("Arena usada", f"{resultado.masa_arena_hueco_g:.1f} g"),
            ]
        )
        if resultado.compactacion_relativa_pct is not None:
            st.metric(
                "Compactación relativa (referencia)", f"{resultado.compactacion_relativa_pct:.1f} %"
            )
            if resultado.cumple_95:
                st.info(
                    "La densidad seca de campo es ≥ 95 % de la MDD ingresada. Verifique el criterio contractual aplicable."
                )
            else:
                st.warning(
                    "La densidad seca de campo es < 95 % de la MDD ingresada. Verifique el criterio contractual aplicable."
                )
        else:
            st.info("No se ingresó MDD; no se calcula compactación relativa.")
        c.mostrar_figura(st.session_state.graficas.get("densidad_campo"))
        c.advertencias(resultado.advertencias)
    else:
        c.estado_ensayo("densidad_campo")
