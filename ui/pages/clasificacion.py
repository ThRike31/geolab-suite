"""Página de clasificación SUCS y AASHTO."""

from __future__ import annotations

import streamlit as st

from core.atterberg import calcular_indice_plasticidad
from core.clasificacion import clasificar_aashto, clasificar_sucs
from core.granulometria import ResultadoGranulometria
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


def _valores_previos():
    """Valores sugeridos a partir de ensayos vigentes o de demostración."""
    gran = resultado_actual("granulometria")
    ll_res = resultado_actual("limite_liquido")
    lp_res = resultado_actual("limite_plastico")
    demo = common.demo.clasificacion()
    modo_demo = bool(st.session_state.get("modo_demo", False))

    grava = arena = finos = cu = cc = p10 = p40 = p200 = None
    if isinstance(gran, ResultadoGranulometria):
        grava = gran.grava_pct
        arena = gran.arena_pct
        finos = gran.finos_pct
        cu = gran.cu
        cc = gran.cc
        p10 = gran.pasa_n10
        p40 = gran.pasa_n40
        p200 = gran.pasa_n200

    ll = ip = None
    if ll_res is not None and lp_res is not None:
        try:
            ll = ll_res.limite_liquido_pct
            ip = calcular_indice_plasticidad(ll, lp_res.limite_plastico_pct)
        except GeoLabError:
            ll = ip = None

    def valor(actual, defecto):
        if actual is not None:
            return float(actual)
        return float(defecto) if modo_demo else 0.0

    return {
        "grava": valor(grava, demo["grava"]),
        "arena": valor(arena, demo["arena"]),
        "finos": valor(finos, demo["finos"]),
        "ll": valor(ll, demo["ll"]),
        "ip": valor(ip, demo["ip"]),
        "cu": valor(cu, demo["cu"]),
        "cc": valor(cc, demo["cc"]),
        "p10": valor(p10, 100.0 - demo["grava"]),
        "p40": valor(p40, 100.0 - demo["grava"] - 10.0),
        "p200": valor(p200, demo["finos"]),
        "sin_ll": ll is None and not modo_demo,
        "sin_cu": cu is None and not modo_demo,
    }


def render() -> None:
    c.titulo_pagina(
        "Clasificación de suelos",
        "Clasificación SUCS (ASTM D2487) y AASHTO M 145. Los datos incompletos producen un resultado indeterminado, nunca una suposición.",
        "ASTM D2487 · AASHTO M 145",
    )
    c.aviso_demo()
    common.nota_metodo(
        "**SUCS:** la frontera de finos es 5–12 %; línea A: IP = 0.73(LL − 20); "
        "Cu ≥ 4 para grava y ≥ 6 para arena, con 1 ≤ Cc ≤ 3 para suelos bien graduados.\n\n"
        "**AASHTO:** se usan los porcentajes que pasan N° 10, N° 40 y N° 200, "
        "además de LL e IP, para asignar grupo e índice de grupo.\n\n"
        "Si cambian la granulometría o los límites de consistencia, estas clasificaciones "
        "se invalidan automáticamente."
    )

    previos = _valores_previos()
    sin_ll = st.checkbox(
        "LL e IP no determinados",
        value=bool(previos["sin_ll"]),
        key=clave_widget("cls_sin_ll"),
        on_change=lambda: invalidar("sucs", "aashto"),
    )
    sin_cu = st.checkbox(
        "Cu y Cc no determinados",
        value=bool(previos["sin_cu"]),
        key=clave_widget("cls_sin_cu"),
        on_change=lambda: invalidar("sucs", "aashto"),
    )

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Fracciones granulométricas")
        grava = st.number_input(
            "% grava",
            min_value=0.0,
            max_value=100.0,
            value=previos["grava"],
            key=clave_widget("cls_grava"),
            on_change=lambda: invalidar("sucs", "aashto"),
        )
        arena = st.number_input(
            "% arena",
            min_value=0.0,
            max_value=100.0,
            value=previos["arena"],
            key=clave_widget("cls_arena"),
            on_change=lambda: invalidar("sucs", "aashto"),
        )
        finos = st.number_input(
            "% finos",
            min_value=0.0,
            max_value=100.0,
            value=previos["finos"],
            key=clave_widget("cls_finos"),
            on_change=lambda: invalidar("sucs", "aashto"),
        )
        if not sin_cu:
            cu = st.number_input(
                "Cu",
                min_value=0.0,
                value=previos["cu"],
                key=clave_widget("cls_cu"),
                on_change=lambda: invalidar("sucs", "aashto"),
            )
            cc = st.number_input(
                "Cc",
                min_value=0.0,
                value=previos["cc"],
                key=clave_widget("cls_cc"),
                on_change=lambda: invalidar("sucs", "aashto"),
            )
        else:
            cu = cc = None

    with col2:
        st.subheader("Plasticidad y tamices AASHTO")
        if sin_ll:
            ll = ip = None
            st.info("LL e IP se tratarán como no determinados.")
        else:
            ll = st.number_input(
                "LL (%)",
                min_value=0.0,
                max_value=200.0,
                value=previos["ll"],
                key=clave_widget("cls_ll"),
                on_change=lambda: invalidar("sucs", "aashto"),
            )
            ip = st.number_input(
                "IP (%)",
                min_value=0.0,
                max_value=150.0,
                value=previos["ip"],
                key=clave_widget("cls_ip"),
                on_change=lambda: invalidar("sucs", "aashto"),
            )
        p10 = st.number_input(
            "% pasa N° 10",
            min_value=0.0,
            max_value=100.0,
            value=previos["p10"],
            key=clave_widget("cls_p10"),
            on_change=lambda: invalidar("sucs", "aashto"),
        )
        p40 = st.number_input(
            "% pasa N° 40",
            min_value=0.0,
            max_value=100.0,
            value=previos["p40"],
            key=clave_widget("cls_p40"),
            on_change=lambda: invalidar("sucs", "aashto"),
        )
        p200 = st.number_input(
            "% pasa N° 200",
            min_value=0.0,
            max_value=100.0,
            value=previos["p200"],
            key=clave_widget("cls_p200"),
            on_change=lambda: invalidar("sucs", "aashto"),
        )
        es_np = st.checkbox(
            "Fracción fina no plástica (NP)",
            value=False,
            key=clave_widget("cls_np"),
            on_change=lambda: invalidar("sucs", "aashto"),
        )

    firma_actual = firma_datos(
        grava, arena, finos, ll, ip, cu, cc, p10, p40, p200, sin_ll, sin_cu, es_np
    )
    sucs = resultado_vigente("sucs", firma_actual)
    aashto = resultado_vigente("aashto", firma_actual)

    if st.button("Clasificar suelo", key="btn_clasificar", type="primary"):
        try:
            sucs = clasificar_sucs(
                grava,
                arena,
                finos,
                None if sin_ll else ll,
                None if sin_ll else ip,
                cu=cu,
                cc=cc,
                es_np=es_np,
            )
            aashto = clasificar_aashto(
                p200,
                p40,
                p10,
                None if sin_ll else ll,
                None if sin_ll else ip,
                es_np=es_np,
            )
            guardar_resultado("sucs", sucs, firma=firma_actual)
            guardar_resultado("aashto", aashto, firma=firma_actual)
            st.success("Clasificaciones calculadas y guardadas.")
        except GeoLabError as exc:
            c.error_calculo(exc)
            sucs = aashto = None

    st.divider()
    if sucs is not None:
        st.subheader("Clasificación SUCS")
        c.metrica_fila(
            [
                ("Símbolo", sucs.etiqueta),
                ("Determinado", "Sí" if sucs.determinado else "No"),
                ("Grupo", sucs.grupo or "—"),
            ]
        )
        st.markdown(f"**Descripción:** {sucs.descripcion}")
        if sucs.motivo:
            st.warning(sucs.motivo)
    else:
        c.estado_ensayo("sucs")

    if aashto is not None:
        st.subheader("Clasificación AASHTO")
        c.metrica_fila(
            [
                ("Grupo", aashto.etiqueta),
                (
                    "Índice de grupo",
                    "—" if aashto.indice_grupo is None else str(aashto.indice_grupo),
                ),
                ("Determinado", "Sí" if aashto.determinado else "No"),
            ]
        )
        st.markdown(f"**Descripción:** {aashto.descripcion}")
        if aashto.motivo:
            st.warning(aashto.motivo)
    else:
        c.estado_ensayo("aashto")
