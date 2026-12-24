"""Página de límites de Atterberg."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.atterberg import (
    ResultadoNoPlastico,
    calcular_indice_plasticidad,
    calcular_limite_liquido,
    calcular_limite_plastico,
    limites_para_reporte,
)
from core.humedad import calcular_especimen
from services.graficas import grafica_carta_plasticidad, grafica_limite_liquido
from ui import componentes as c
from ui.pages import _comun as common
from ui.state import firma_datos, guardar_resultado, invalidar, resultado_vigente
from utils.excepciones import GeoLabError, ValidacionError
from utils.formato import decimal_visible

_GOLPES = "Golpes (N)"
_DETERMINACION = "Determinación"
_MASAS = ["Masa recipiente (g)", "Recipiente + suelo húmedo (g)", "Recipiente + suelo seco (g)"]
_HUMEDAD = "Humedad (%)"


def _capturar_pesadas(clave: str, demo_pct: pd.DataFrame, *, es_ll: bool):
    columnas = [_GOLPES, *_MASAS] if es_ll else _MASAS
    # Ejemplo sintético con 100 g de suelo seco. Sus humedades reproducen la demostración anterior.
    demo = pd.DataFrame(
        [
            [*([golpes] if es_ll else []), 20.0, 120.0 + humedad, 120.0]
            for golpes, humedad in common.filas(demo_pct)
        ],
        columns=columnas,
    )
    plantilla = pd.DataFrame(float("nan"), index=range(3 if es_ll else 2), columns=columnas)
    config = {columna: st.column_config.NumberColumn(format="%.2f") for columna in _MASAS}
    if es_ll:
        config[_GOLPES] = st.column_config.NumberColumn()
    df = common.editor(
        f"{clave}_pesadas",
        columnas,
        demo,
        vacio_df=plantilla,
        column_config=config,
        invalidar_claves=(clave,),
    )
    captura = common.filas(df)
    encabezado = [_GOLPES if es_ll else _DETERMINACION, *_MASAS, _HUMEDAD]
    entradas = [encabezado]
    lecturas = []
    errores = []
    for indice, fila in enumerate(captura, 1):
        identificador = fila[0] if es_ll else indice
        masas = fila[1:] if es_ll else fila
        humedad = None
        estado = "Calculada"
        try:
            if any(common.es_vacio(masa) for masa in masas):
                raise ValidacionError("Complete las tres pesadas.")
            humedad = calcular_especimen(f"Determinación {indice}", *masas).humedad_pct
        except GeoLabError as exc:
            estado = "Revise las pesadas"
            errores.append(f"Fila {indice}. {exc}")
        lecturas.append([identificador, humedad, estado])
        entradas.append([identificador, *masas, humedad])
    if lecturas:
        st.dataframe(
            pd.DataFrame(lecturas, columns=[encabezado[0], _HUMEDAD, "Estado"]),
            hide_index=True,
            column_config={_HUMEDAD: st.column_config.NumberColumn(format="%.2f")},
        )
    return entradas, firma_datos("pesadas", captura), errores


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
        "El control interno exige al menos tres determinaciones con golpes enteros distintos, "
        "ajuste decreciente y cobertura de 25 golpes.\n\n"
        "**Límite plástico:** promedio de al menos dos determinaciones. "
        "**IP = LL − LP**; si LP > LL el cálculo se rechaza."
    )

    porcentajes = common.campo(
        st.checkbox,
        "Ingresar humedades ya calculadas (%)",
        "limites_porcentajes",
        "limite_liquido",
        "limite_plastico",
        value=False,
    )
    if not porcentajes:
        st.caption("Ingrese las pesadas. La humedad se calcula al confirmar las celdas.")
    tab_ll, tab_lp = st.tabs(["Límite líquido", "Límite plástico"])
    with tab_ll:
        errores_ll = []
        if porcentajes:
            df_ll = common.editor(
                "limite_liquido",
                [_GOLPES, _HUMEDAD],
                common.demo.limite_liquido(),
                invalidar_claves=("limite_liquido",),
                column_config={_HUMEDAD: st.column_config.NumberColumn(format="%.2f")},
            )
            entradas_ll = [list(df_ll.columns), *[list(fila) for fila in common.filas(df_ll)]]
            firma_ll = common.firma(df_ll, "porcentajes")
        else:
            entradas_ll, firma_ll, errores_ll = _capturar_pesadas(
                "limite_liquido", common.demo.limite_liquido(), es_ll=True
            )
        resultado_ll = resultado_vigente("limite_liquido", firma_ll)
        if st.button("Calcular límite líquido", key="btn_ll", type="primary"):
            try:
                if errores_ll:
                    raise ValidacionError(" ".join(errores_ll))
                puntos_ll = [(fila[0], fila[-1]) for fila in entradas_ll[1:]]
                resultado_ll = calcular_limite_liquido(puntos_ll)
                figura = grafica_limite_liquido(
                    resultado_ll.puntos,
                    resultado_ll.limite_liquido_pct,
                    resultado_ll.pendiente,
                    resultado_ll.intercepto,
                )
                guardar_resultado(
                    "limite_liquido",
                    resultado_ll,
                    figura=figura,
                    firma=firma_ll,
                    entradas=entradas_ll,
                )
                st.success("Límite líquido calculado y guardado.")
            except GeoLabError as exc:
                invalidar("limite_liquido")
                c.error_calculo(exc)
                resultado_ll = None

    with tab_lp:
        es_np = common.campo(
            st.checkbox,
            "Fracción ensayada no plástica (NP)",
            "limites_np",
            "limite_plastico",
            value=False,
            help="Marque esta condición solo si se observó durante el ensayo.",
        )
        errores_lp = []
        if es_np:
            entradas_lp = [["Condición observada", "Valor"], ["No plástica", "NP"]]
            firma_lp = firma_datos(entradas_lp)
        elif porcentajes:
            columnas = [_DETERMINACION, "Límite plástico (%)"]
            df_lp = common.editor(
                "limite_plastico",
                columnas,
                common.demo.limite_plastico(),
                invalidar_claves=("limite_plastico",),
                column_config={columnas[-1]: st.column_config.NumberColumn(format="%.2f")},
            )
            entradas_lp = [columnas, *[list(fila) for fila in common.filas(df_lp)]]
            firma_lp = firma_datos(entradas_lp, "porcentajes")
        else:
            entradas_lp, firma_lp, errores_lp = _capturar_pesadas(
                "limite_plastico", common.demo.limite_plastico(), es_ll=False
            )
        resultado_lp = resultado_vigente("limite_plastico", firma_lp)
        if st.button(
            "Registrar NP" if es_np else "Calcular límite plástico", key="btn_lp", type="primary"
        ):
            try:
                if errores_lp:
                    raise ValidacionError(" ".join(errores_lp))
                resultado_lp = (
                    ResultadoNoPlastico()
                    if es_np
                    else calcular_limite_plastico([fila[-1] for fila in entradas_lp[1:]])
                )
                guardar_resultado(
                    "limite_plastico", resultado_lp, firma=firma_lp, entradas=entradas_lp
                )
                st.success(
                    "Condición NP guardada." if es_np else "Límite plástico calculado y guardado."
                )
            except GeoLabError as exc:
                invalidar("limite_plastico")
                c.error_calculo(exc)
                resultado_lp = None

    if resultado_ll is None and resultado_lp is None:
        return

    np_observado = isinstance(resultado_lp, ResultadoNoPlastico)
    ll = resultado_ll.limite_liquido_pct if resultado_ll is not None else None
    lp = resultado_lp.limite_plastico_pct if resultado_lp is not None and not np_observado else None
    ip = None
    ip_error = None
    if ll is not None and lp is not None:
        try:
            ip = calcular_indice_plasticidad(ll, lp)
        except ValidacionError as exc:
            ip_error = exc

    def mostrar(limite: float | None) -> str:
        return decimal_visible(limite, 2) if limite is not None else "No determinable"

    st.subheader("Resultados de Atterberg")
    st.table(
        pd.DataFrame(
            [
                [
                    mostrar(ll),
                    "NP" if np_observado else mostrar(lp),
                    "NP" if np_observado else mostrar(ip),
                ]
            ],
            columns=[
                "Límite líquido LL (%)",
                "Límite plástico LP (%)",
                "Índice de plasticidad IP (%)",
            ],
        ),
        hide_index=True,
    )
    ip_entero = None
    if ll is not None and lp is not None:
        ll_entero, lp_entero, ip_entero = limites_para_reporte(ll, lp)
        ip_reporte = str(ip_entero) if ip_entero is not None else "No determinable"
        st.caption(
            f"Reporte al entero · LL = {ll_entero} %, LP = {lp_entero} %, IP = {ip_reporte}."
        )
        if ip_error is not None:
            c.error_calculo(ip_error)
        elif ip_entero is None:
            st.warning(
                "LL y LP al entero no permiten un IP positivo. Revise las lecturas o registre NP."
            )
    elif np_observado:
        st.caption("Fracción fina registrada como no plástica (NP).")
    else:
        st.caption("Complete ambos límites para obtener el índice de plasticidad.")

    if resultado_ll is not None:
        st.caption(
            f"Curva de fluidez · {resultado_ll.n_puntos} determinaciones · "
            f"pendiente {resultado_ll.pendiente:.4f} · R² {resultado_ll.r2:.4f}."
        )
        c.advertencias(resultado_ll.advertencias)
        c.mostrar_figura(st.session_state.graficas.get("limite_liquido"))
    if resultado_lp is not None and not np_observado:
        st.caption(
            f"Límite plástico · {resultado_lp.n_puntos} determinaciones · "
            f"desviación estándar {resultado_lp.desviacion_pct:.2f} pp."
        )
        c.advertencias(resultado_lp.advertencias)
    if ip_entero is not None:
        c.mostrar_figura(
            _figura_plasticidad(ll_entero, ip_entero),
            "Carta de plasticidad SUCS con los valores de reporte.",
        )
