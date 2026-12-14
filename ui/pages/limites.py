"""Página de límites de Atterberg."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.atterberg import (
    calcular_indice_plasticidad,
    calcular_limite_liquido,
    calcular_limite_plastico,
)
from services.graficas import grafica_carta_plasticidad, grafica_limite_liquido
from ui import componentes as c
from ui.pages import _comun as common
from ui.state import guardar_resultado, resultado_vigente
from utils.excepciones import GeoLabError


@st.cache_data(show_spinner=False, max_entries=32)
def _figura_plasticidad(ll: float, ip: float) -> bytes:
    return grafica_carta_plasticidad(ll, ip)


def render() -> None:
    c.titulo_pagina(
        "Límites de consistencia",
        "Recta de fluidez semilogarítmica para el límite líquido y promedio de determinaciones para el límite plástico.",
        "ASTM D4318 · NTP 339.129",
    )
    c.aviso_demo()
    common.nota_metodo(
        "**Límite líquido:** se ajusta w = m·log10(N) + b y se evalúa a 25 golpes. "
        "Se exigen al menos tres determinaciones con golpes distintos; ASTM D4318 recomienda "
        "trabajar entre 10 y 40 golpes.\n\n"
        "**Límite plástico:** promedio de al menos dos determinaciones. "
        "**IP = LL − LP**; si LP > LL el cálculo se rechaza."
    )

    col_ll, col_lp = st.columns(2)
    with col_ll:
        st.subheader("Límite líquido")
        df_ll = common.editor(
            "limite_liquido",
            ["Golpes (N)", "Humedad (%)"],
            common.demo.limite_liquido(),
            invalidar_claves=("limite_liquido", "sucs", "aashto"),
        )
        puntos_ll = common.filas(df_ll)
        firma_ll = common.firma(df_ll)
        resultado_ll = resultado_vigente("limite_liquido", firma_ll)
        if st.button("Calcular límite líquido", key="btn_ll", type="primary"):
            try:
                resultado_ll = calcular_limite_liquido(puntos_ll)
                figura = grafica_limite_liquido(
                    resultado_ll.puntos,
                    resultado_ll.limite_liquido_pct,
                    resultado_ll.pendiente,
                    resultado_ll.intercepto,
                )
                guardar_resultado("limite_liquido", resultado_ll, figura=figura, firma=firma_ll)
                st.success("Límite líquido calculado y guardado.")
            except GeoLabError as exc:
                c.error_calculo(exc)
                resultado_ll = None

    with col_lp:
        st.subheader("Límite plástico")
        df_lp = common.editor(
            "limite_plastico",
            ["Determinación", "Límite plástico (%)"],
            common.demo.limite_plastico(),
            invalidar_claves=("limite_plastico", "sucs", "aashto"),
        )
        valores_lp = []
        for fila in common.filas(df_lp):
            if len(fila) > 1:
                valores_lp.append(fila[1])
        firma_lp = common.firma_lista(valores_lp)
        resultado_lp = resultado_vigente("limite_plastico", firma_lp)
        if st.button("Calcular límite plástico", key="btn_lp", type="primary"):
            try:
                resultado_lp = calcular_limite_plastico(valores_lp)
                guardar_resultado("limite_plastico", resultado_lp, firma=firma_lp)
                st.success("Límite plástico calculado y guardado.")
            except GeoLabError as exc:
                c.error_calculo(exc)
                resultado_lp = None

    st.divider()

    if resultado_ll is not None:
        st.subheader("Resultado del límite líquido")
        c.metrica_fila(
            [
                ("LL", f"{resultado_ll.limite_liquido_pct:.1f} %"),
                ("Pendiente m", f"{resultado_ll.pendiente:.4f}"),
                ("R²", f"{resultado_ll.r2:.4f}"),
                ("Determinaciones", str(resultado_ll.n_puntos)),
            ]
        )
        tabla_ll = pd.DataFrame(
            [{"Golpes (N)": n, "Humedad (%)": w} for n, w in resultado_ll.puntos]
        )
        c.tabla(tabla_ll)
        c.mostrar_figura(st.session_state.graficas.get("limite_liquido"))
        c.advertencias(resultado_ll.advertencias)

    if resultado_lp is not None:
        st.subheader("Resultado del límite plástico")
        c.metrica_fila(
            [
                ("LP", f"{resultado_lp.limite_plastico_pct:.1f} %"),
                ("Desviación estándar", f"{resultado_lp.desviacion_pct:.2f} %"),
                ("Determinaciones", str(resultado_lp.n_puntos)),
            ]
        )
        c.advertencias(resultado_lp.advertencias)

    if resultado_ll is not None and resultado_lp is not None:
        try:
            ip = calcular_indice_plasticidad(
                resultado_ll.limite_liquido_pct,
                resultado_lp.limite_plastico_pct,
            )
        except GeoLabError as exc:
            c.error_calculo(exc)
        else:
            st.subheader("Índice de plasticidad")
            c.metrica_fila(
                [
                    ("IP = LL − LP", f"{ip:.1f} %"),
                    ("LL", f"{resultado_ll.limite_liquido_pct:.1f} %"),
                    ("LP", f"{resultado_lp.limite_plastico_pct:.1f} %"),
                ]
            )
            c.mostrar_figura(
                _figura_plasticidad(resultado_ll.limite_liquido_pct, ip),
                "Carta de plasticidad SUCS: referencia visual, no sustituye la clasificación.",
            )
    elif resultado_ll is not None or resultado_lp is not None:
        st.info("Complete y calcule ambos límites para obtener el índice de plasticidad.")
