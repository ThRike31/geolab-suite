"""Página del ensayo CBR."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.cbr import calcular_cbr, estimar_cbr_95_mdd
from core.proctor import ResultadoProctor
from services.graficas import grafica_cbr
from ui import componentes as c
from ui.pages import _comun as common
from ui.state import (
    clave_widget,
    firma_datos,
    guardar_resultado,
    invalidar,
    resultado_actual,
    resultado_vigente,
)
from utils.excepciones import GeoLabError

GOLPES = (56, 25, 10)
PENETRACIONES = [0.025, 0.050, 0.075, 0.100, 0.150, 0.200, 0.300, 0.400, 0.500]
DENSIDADES_DEMO = {56: 1.95, 25: 1.88, 10: 1.80}


def _molde_vacio() -> pd.DataFrame:
    return pd.DataFrame(
        {"Penetración (pulg)": PENETRACIONES, "Carga (lb)": [None] * len(PENETRACIONES)}
    )


def render() -> None:
    c.titulo_pagina(
        "Ensayo CBR",
        'Curvas carga–penetración, corrección de origen y CBR a 0.1" y 0.2" según ASTM D1883.',
        "ASTM D1883 · NTP 339.145",
    )
    c.aviso_demo()
    common.nota_metodo(
        '**Cargas patrón:** 3000 lb para 0.1" y 4500 lb para 0.2". '
        "La corrección de origen se aplica cuando la rama inicial es cóncava hacia arriba. "
        'Si el CBR a 0.2" es mayor que el de 0.1", se adopta el de 0.2".\n\n'
        "Este módulo **no** denomina el resultado «CBR al 95 % de la MDD». Esa estimación "
        "solo se muestra si existen al menos dos moldes con densidad seca y el objetivo "
        "queda dentro del intervalo ensayado; se marca explícitamente como interpolación."
    )

    proctor = resultado_actual("proctor")
    mdd_proctor = (
        proctor.mdd_g_cm3 if isinstance(proctor, ResultadoProctor) and proctor.valido else None
    )

    if mdd_proctor is None:
        mdd_manual = st.number_input(
            "MDD de referencia para estimación opcional (g/cm³)",
            min_value=0.0,
            value=float(common.demo_o(1.85, 0.0)),
            step=0.01,
            key=clave_widget("cbr_mdd"),
            help="Déjelo en cero si no desea estimar el CBR al 95 % de la MDD.",
        )
        mdd_ref = mdd_manual if mdd_manual > 0 else None
    else:
        mdd_ref = mdd_proctor
        st.caption(f"MDD vigente del Proctor: {mdd_proctor:.3f} g/cm³")

    densidades: dict[int, float] = {}
    columnas_dens = st.columns(3)
    for col, golpes in zip(columnas_dens, GOLPES, strict=True):
        with col:
            valor = st.number_input(
                f"Densidad seca — {golpes} golpes (g/cm³)",
                min_value=0.0,
                value=float(common.demo_o(DENSIDADES_DEMO[golpes], 0.0)),
                step=0.01,
                key=clave_widget(f"cbr_densidad_{golpes}"),
                help="Opcional. Se usa solo para la estimación por interpolación; no altera el CBR del molde.",
                on_change=lambda: invalidar("cbr"),
            )
            if valor > 0:
                densidades[golpes] = valor

    moldes: dict[int, tuple[list[float], list[float]]] = {}
    tabs = st.tabs([f"{g} golpes" for g in GOLPES])
    for tab, golpes in zip(tabs, GOLPES, strict=True):
        with tab:
            df = common.editor(
                f"cbr_{golpes}",
                ["Penetración (pulg)", "Carga (lb)"],
                common.demo.cbr(golpes),
                num_rows="fixed",
                vacio_df=_molde_vacio(),
                invalidar_claves=("cbr",),
            )
            pares = [
                (fila[0], fila[1])
                for fila in common.filas(df)
                if len(fila) >= 2 and not common.es_vacio(fila[0]) and not common.es_vacio(fila[1])
            ]
            if pares:
                moldes[golpes] = (
                    [p[0] for p in pares],
                    [p[1] for p in pares],
                )

    firma_actual = firma_datos(moldes, densidades)
    resultados = resultado_vigente("cbr", firma_actual)
    if resultados is not None and not isinstance(resultados, tuple):
        resultados = None

    if st.button("Calcular CBR", key="btn_cbr", type="primary"):
        try:
            if not moldes:
                st.error("Registre al menos un molde con cargas.")
                invalidar("cbr")
                resultados = None
            else:
                resultados = calcular_cbr(
                    moldes,
                    densidades_secas_g_cm3=densidades,
                    aplicar_correccion_origen=True,
                )
                figura = grafica_cbr(resultados)
                guardar_resultado("cbr", resultados, figura=figura, firma=firma_actual)
                st.success("CBR calculado y guardado.")
        except GeoLabError as exc:
            invalidar("cbr")
            c.error_calculo(exc)
            resultados = None

    if resultados:
        c.estado_ensayo("cbr")
        c.tabla(
            pd.DataFrame(
                [
                    {
                        "Golpes": r.golpes,
                        'CBR 0.1" (%)': round(r.cbr_01_pct, 1),
                        'CBR 0.2" (%)': round(r.cbr_02_pct, 1),
                        "CBR de diseño (%)": round(r.cbr_diseno_pct, 1),
                        "Densidad seca (g/cm³)": None
                        if r.densidad_seca_g_cm3 is None
                        else round(r.densidad_seca_g_cm3, 3),
                        "Origen corregido": "Sí" if r.origen_corregido else "No",
                    }
                    for r in resultados
                ]
            )
        )
        c.mostrar_figura(st.session_state.graficas.get("cbr"))
        for r in resultados:
            c.advertencias(r.advertencias)
        st.info(
            "El CBR de diseño se adopta según ASTM D1883 para cada molde. "
            "La selección del valor de diseño del pavimento requiere el criterio del "
            "ingeniero y no se deduce automáticamente de estos porcentajes."
        )

        if mdd_ref is not None:
            estimacion = estimar_cbr_95_mdd(resultados, mdd_ref)
            st.subheader("Estimación CBR al 95 % de la MDD")
            if estimacion.determinada and estimacion.cbr_pct is not None:
                st.metric("CBR estimado", f"{estimacion.cbr_pct:.1f} %")
                st.caption(
                    f"Densidad objetivo: {estimacion.densidad_objetivo_g_cm3:.3f} g/cm³. "
                    f"{estimacion.etiqueta}"
                )
            else:
                st.info(estimacion.motivo or "La estimación no es determinable.")
                st.caption(estimacion.etiqueta)
        else:
            st.caption("No hay MDD de referencia; no se calcula la estimación al 95 %.")
    else:
        c.estado_ensayo("cbr")
