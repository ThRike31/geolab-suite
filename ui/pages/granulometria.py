"""Página de análisis granulométrico."""

from __future__ import annotations

from dataclasses import replace

import pandas as pd
import streamlit as st

from core.granulometria import (
    ResultadoGranulometria,
    calcular_granulometria,
)
from services.graficas import grafica_granulometria
from ui import componentes as c
from ui.pages import _comun as common
from ui.pages._tamices import COLUMNAS, configurar_serie, editor_tamices
from ui.state import firma_datos, guardar_resultado, invalidar, resultado_vigente
from utils.excepciones import GeoLabError, ValidacionError
from utils.formato import decimal_visible


def _fmt(valor: float | None, decimales: int = 2, sufijo: str = "") -> str:
    return "No determinable" if valor is None else decimal_visible(valor, decimales) + sufijo


def _mostrar_resultado(resultado: ResultadoGranulometria) -> None:
    st.subheader("Balance de masas")
    c.metrica_fila(
        [
            ("Masa retenida en tamices (g)", _fmt(resultado.suma_retenida_g)),
            ("Masa pesada en el fondo (g)", _fmt(resultado.masa_pan_g)),
            ("Diferencia de tamizado (g)", _fmt(resultado.diferencia_masa_g)),
        ]
    )
    if resultado.lavado_previo:
        c.metrica_fila(
            [
                ("Finos del lavado (g)", _fmt(resultado.masa_finos_lavado_g)),
                (
                    "Diferencia independiente de lavado (g)",
                    "Sin pesada separada"
                    if resultado.diferencia_lavado_g is None
                    else _fmt(resultado.diferencia_lavado_g),
                ),
            ]
        )
        st.caption(f"Origen de los finos del lavado · {resultado.origen_finos_lavado}.")
    st.caption(
        "Balance para la transferencia · " + ("Cerrado" if resultado.balance_cerrado else "Abierto")
    )
    c.advertencias(resultado.advertencias)

    st.subheader("Resumen granulométrico experimental")
    if not resultado.balance_cerrado:
        st.warning("Resultados provisionales. El balance de masas impide usarlos para clasificar.")
    st.table(
        pd.DataFrame(
            [[_fmt(fraccion) for fraccion in resultado.fracciones_experimentales]],
            columns=["Grava (%)", "Arena (%)", "Finos (%)"],
        ),
        hide_index=True,
    )
    pasantes, parametros = st.columns([1.5, 1])
    with pasantes:
        st.markdown("**Pasantes en los tamices registrados**")
        st.table(
            pd.DataFrame(
                [
                    (
                        f"N.º {numero}",
                        _fmt(punto.abertura_mm, 3) if punto else "—",
                        _fmt(punto.pct_pasa if punto else None),
                        resultado.origen_pasante(punto.abertura_mm) if punto else "—",
                    )
                    for numero, punto in resultado.tamices_experimentales.items()
                ],
                columns=["Tamiz", "Abertura (mm)", "Pasa (%)", "Procedencia"],
            ),
            hide_index=True,
        )
    with parametros:
        st.markdown("**Diámetros efectivos y coeficientes**")
        st.table(
            pd.DataFrame(
                [(f"D{n} (mm)", _fmt(getattr(resultado, f"d{n}"))) for n in (10, 30, 60)]
                + [
                    ("Cu · Uniformidad", _fmt(resultado.cu)),
                    ("Cc · Curvatura", _fmt(resultado.cc)),
                ],
                columns=["Parámetro", "Valor"],
            ),
            hide_index=True,
        )
    st.caption(
        "El pasante N.º 200 es un porcentaje calculado sobre la masa seca inicial. "
        "La masa pesada del fondo se registra en gramos. "
        "Los pasantes utilizados y su procedencia se muestran en Clasificación."
    )
    st.subheader("Curva granulométrica")
    c.mostrar_figura(
        st.session_state.graficas.get("granulometria"),
        "Curva granulométrica de los tamices activos.",
    )
    st.subheader("Resultados por tamiz")
    filas = [
        (
            p.tamiz,
            _fmt(p.abertura_mm, 3),
            _fmt(p.peso_retenido_g),
            _fmt(p.pct_retenido),
            _fmt(p.pct_retenido_acumulado),
            _fmt(p.pct_pasa),
        )
        for p in resultado.puntos
    ]
    if resultado.fondo_medido:
        filas.append(
            (
                "Fondo medido",
                "—",
                _fmt(resultado.masa_pan_g),
                _fmt(100 * resultado.masa_pan_g / resultado.peso_total_g),
                "—",
                "—",
            )
        )
    c.tabla(
        pd.DataFrame(
            filas,
            columns=[
                "Tamiz o fondo",
                "Abertura (mm)",
                "Masa (g)",
                "Retenido (%)",
                "Acumulado (%)",
                "Pasa (%)",
            ],
        )
    )


def render() -> None:
    c.titulo_pagina(
        "Análisis granulométrico",
        "Curva de distribución por tamizado. La interpolación es semilogarítmica y no extrapola fuera de los tamices ensayados.",
        "ASTM D6913 · NTP 339.128",
    )
    c.aviso_demo()
    common.nota_metodo(
        "**Balance de masas:** registre la masa del fondo por pesada independiente. "
        "Solo un balance cerrado habilita el traspaso automático a Clasificación (control interno).\n\n"
        "**Con lavado previo:** las pesadas antes y después del lavado deben ser del mismo espécimen. "
        "Use la misma abertura N° 200 para el lavado y para el último tamiz seco. "
        "Si hubo derrames, revise las pesadas antes de atribuir la diferencia del lavado a los finos.\n\n"
        "**D10, D30 y D60:** se interpolan linealmente contra log10(abertura). Si el porcentaje "
        "objetivo no está dentro del rango medido, el diámetro se reporta como no determinable. "
        "**Cu = D60/D10** y **Cc = D30²/(D10·D60)**."
    )

    st.subheader("Configuración del ensayo")
    configuracion, procedimiento = st.columns([1, 1])
    with configuracion:
        serie, borrador = configurar_serie()
    with procedimiento:
        lavado = common.campo(
            st.checkbox,
            "Lavado previo sobre el tamiz N° 200",
            "gran_lavado",
            "granulometria",
            value=False,
        )
    st.subheader("Masas experimentales")
    col_inicial, col_fondo = st.columns(2)
    with col_inicial:
        total = common.campo(
            st.number_input,
            "Masa seca inicial (g)",
            "gran_total",
            "granulometria",
            min_value=0.0,
            value=common.demo_o(1000.0, None),
            step=0.01,
            format="%.2f",
            help="Masa seca del espécimen antes del lavado o, si es tamizado seco, antes de tamizar.",
        )
    with col_fondo:
        fondo = common.campo(
            st.number_input,
            "Masa medida en el fondo (g)",
            "gran_fondo",
            "granulometria",
            min_value=0.0,
            value=common.demo_o(300.0, None),
            step=0.01,
            format="%.2f",
            help="Fondo del tamizado seco. Ingrese cero si la pesada dio cero.",
        )
    posterior = finos_medidos = None
    if lavado:
        col_posterior, col_finos = st.columns(2)
        with col_posterior:
            posterior = common.campo(
                st.number_input,
                "Masa seca posterior al lavado (g)",
                "gran_post_lavado",
                "granulometria",
                min_value=0.0,
                step=0.01,
                format="%.2f",
                value=None,
                help="Pese seco todo el material recuperado del lavado antes de tamizar.",
            )
        with col_finos:
            finos_medidos = common.campo(
                st.number_input,
                "Finos del lavado pesados por separado (g, opcional)",
                "gran_finos_lavado",
                "granulometria",
                min_value=0.0,
                step=0.01,
                format="%.2f",
                value=None,
                help="Si se deja vacío, se usa la diferencia entre las masas secas inicial y posterior.",
            )
    filas = editor_tamices(serie, borrador)
    firma_actual = firma_datos(serie, filas, total, fondo, lavado, posterior, finos_medidos)
    resultado = resultado_vigente("granulometria", firma_actual)

    if c.boton_calcular("Calcular granulometría", key="btn_gran"):
        try:
            if lavado and posterior is None:
                raise ValidacionError("Registre la masa seca posterior al lavado.")
            if fondo is None:
                raise ValidacionError(
                    "Registre la masa medida en el fondo. Ingrese 0 si la pesada dio cero."
                )
            masas = {
                "masa_fondo_g": fondo,
                "masa_seca_post_lavado_g": posterior,
                "masa_finos_lavado_medida_g": finos_medidos,
            }
            resultado = calcular_granulometria(total, filas, **masas)
            resultado = replace(resultado, serie_tamices=serie)
            figura = grafica_granulometria(resultado)
            guardar_resultado(
                "granulometria",
                resultado,
                figura=figura,
                firma=firma_actual,
                entradas=[COLUMNAS, *[list(fila) for fila in filas]],
            )
            st.success("Granulometría calculada y guardada.")
        except GeoLabError as exc:
            invalidar("granulometria")
            c.error_calculo(exc)
            resultado = None

    c.estado_ensayo("granulometria")
    if resultado is not None:
        _mostrar_resultado(resultado)
