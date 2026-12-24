"""Clasificación SUCS y AASHTO con procedencia de las entradas."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.atterberg import ResultadoNoPlastico, limites_para_reporte
from core.clasificacion import ResultadoAASHTO, ResultadoSUCS, clasificar_aashto, clasificar_sucs
from core.granulometria import ResultadoGranulometria
from ui import componentes as c
from ui.pages import _comun as common
from ui.state import firma_datos, guardar_resultado, invalidar, resultado_actual, resultado_vigente
from utils.excepciones import GeoLabError, ValidacionError
from utils.formato import decimal_visible

PASANTES = {
    "p4": ("Pasa N° 4 (%)", 4.75),
    "p10": ("Pasa N° 10 (%)", 2.0),
    "p40": ("Pasa N° 40 (%)", 0.425),
    "p200": ("Pasa N° 200 (%)", 0.075),
}
PARAMETROS = {"cu": "Cu", "cc": "Cc", "ll": "LL (%)", "ip": "IP (%)"}
FRACCIONES = {"grava": "Grava (%)", "arena": "Arena (%)", "finos": "Finos (%)"}


def _mostrar_bloqueo_balance(gran: ResultadoGranulometria) -> None:
    detalles = ["**Clasificación bloqueada por balance de masas.**"]
    diferencia = gran.diferencia_masa_g
    if diferencia is None:
        detalles.append("Falta la pesada independiente del fondo.")
    elif diferencia != 0:
        if gran.lavado_previo:
            base = gran.masa_seca_post_lavado_g
            etiqueta = "Masa seca después del lavado"
        else:
            base = gran.peso_total_g
            etiqueta = "Masa seca inicial"
        recuperada = gran.suma_retenida_g + gran.masa_pan_g
        cantidad = (
            f"{abs(diferencia):.4g}"
            if abs(diferencia) < 0.005
            else decimal_visible(abs(diferencia), 2)
        )
        tipo = "Faltan" if diferencia > 0 else "Sobran"
        detalles.append(
            f"{etiqueta}: **{decimal_visible(base, 2)} g**. "
            f"Tamices y fondo: **{decimal_visible(recuperada, 2)} g**. "
            f"{tipo} **{cantidad} g** en el balance de tamizado."
        )
    if gran.diferencia_lavado_g not in (None, 0):
        recuperada = gran.masa_seca_post_lavado_g + gran.masa_finos_lavado_g
        diferencia = gran.diferencia_lavado_g
        cantidad = (
            f"{abs(diferencia):.4g}"
            if abs(diferencia) < 0.005
            else decimal_visible(abs(diferencia), 2)
        )
        tipo = "Faltan" if diferencia > 0 else "Sobran"
        detalles.append(
            f"Masa seca inicial: **{decimal_visible(gran.peso_total_g, 2)} g**. "
            f"Masa seca posterior y finos pesados: **{decimal_visible(recuperada, 2)} g**. "
            f"{tipo} **{cantidad} g** en el balance de lavado."
        )
    detalles.append("Revisa las pesadas en Granulometría y vuelve a calcular.")
    st.warning("\n\n".join(detalles))
    st.button("Clasificar suelo", key="btn_clasificar", type="primary", disabled=True)


def _leer_ensayos(
    gran: ResultadoGranulometria | None,
) -> tuple[dict, dict, tuple[float, float] | None]:
    ll = resultado_actual("limite_liquido")
    lp = resultado_actual("limite_plastico")
    valores = dict.fromkeys((*PASANTES, *PARAMETROS))
    origen = dict.fromkeys(valores, "Sin resultado")
    cotas = None
    if gran is not None and any(
        punto.abertura_mm >= 75.0 and punto.peso_retenido_g > 0.0 for punto in gran.puntos
    ):
        st.warning(
            "La granulometría incluye material retenido en tamices de 75 mm o mayores. "
            "Para clasificar, use los porcentajes de la fracción que pasa 75 mm."
        )
    elif gran is not None:
        for clave, (_, abertura) in PASANTES.items():
            valores[clave] = getattr(gran, f"pasa_n{clave[1:]}")
            origen[clave] = gran.origen_pasante(abertura)
        valores["p200"], origen["p200"], cotas = gran.corte_n200_para_clasificacion()
        if valores["p200"] is None:
            st.warning(origen["p200"] + ". GeoLab evita extrapolar el pasante del N° 200.")
        elif cotas is not None:
            st.caption(
                "El pasante nominal N° 200 es una estimación. Se verifica la clasificación en todo el intervalo acotado por los tamices medidos."
            )
        for clave in ("cu", "cc"):
            valores[clave] = getattr(gran, clave)
            origen[clave] = "Granulometría" if valores[clave] is not None else "No determinable"

    valores["np"] = isinstance(lp, ResultadoNoPlastico)
    origen["np"] = "Atterberg" if valores["np"] else "Sin registro NP"
    if ll is not None:
        valores["ll"] = round(ll.limite_liquido_pct)
        origen["ll"] = "Atterberg (entero)"
        if lp is not None and not valores["np"]:
            _, _, valores["ip"] = limites_para_reporte(
                ll.limite_liquido_pct, lp.limite_plastico_pct
            )
            origen["ip"] = "LL − LP de Atterberg (enteros)"
            if valores["ip"] is None:
                st.warning(
                    "LL y LP al entero no permiten un IP positivo. Revise o registre NP en Atterberg."
                )
    return valores, origen, cotas


def _verificar_cotas(resultado, valores, cotas):
    """Comprueba símbolo e IG en todas las ramas posibles del corte nominal."""
    inferior, superior = cotas
    ll, ip, np = valores["ll"], valores["ip"], valores["np"]
    motivo = (
        f"El intervalo del pasante a 0.075 mm ({inferior:.4f}–{superior:.4f} %) "
        "permite resultados distintos. Se necesita medir el pasante nominal para resolverlo."
    )
    if isinstance(resultado, ResultadoAASHTO):
        superior = min(superior, valores["p40"])
        # M 145 opera sobre enteros. Los extremos y los enteros interiores
        # cubren todos los valores redondeados alcanzables, incluidos empates.
        posibles = (inferior, superior, *range(round(inferior) + 1, round(superior)))
        for p200 in posibles:
            caso = clasificar_aashto(p200, valores["p40"], valores["p10"], ll, ip, es_np=np)
            if (caso.simbolo, caso.indice_grupo) != (resultado.simbolo, resultado.indice_grupo):
                return ResultadoAASHTO("Indeterminada", motivo, None, False, motivo=motivo)
    else:
        p4, grava = valores["p4"], valores["grava"]
        superior = min(superior, p4)
        # Fronteras de SUCS, incluido el empate grava/arena. Entre fronteras
        # la rama es constante; corregir los extremos sería perder los empates.
        cortes = sorted(
            {
                inferior,
                superior,
                *(f for f in (5.0, 12.0, 50.0, p4 - grava) if inferior < f < superior),
            }
        )
        posibles = [*cortes, *((a + b) / 2 for a, b in zip(cortes, cortes[1:], strict=False))]
        for p200 in posibles:
            caso = clasificar_sucs(
                grava, p4 - p200, p200, ll, ip, cu=valores["cu"], cc=valores["cc"], es_np=np
            )
            if caso.simbolo != resultado.simbolo:
                return ResultadoSUCS("Indeterminada", motivo, False, motivo=motivo)
    return resultado


def _leer_manual() -> tuple[dict, dict]:
    valores = {}
    col_tamices, col_parametros = st.columns(2)
    with col_tamices:
        for clave, (etiqueta, _) in PASANTES.items():
            valores[clave] = common.campo(
                st.number_input,
                etiqueta,
                f"cls_{clave}",
                "sucs",
                "aashto",
                min_value=0.0,
                max_value=100.0,
                step=0.1,
                format="%.2f",
                value=None,
            )
    with col_parametros:
        valores["np"] = common.campo(
            st.checkbox,
            "Fracción fina no plástica (NP)",
            "cls_np",
            "sucs",
            "aashto",
            value=False,
        )
        for clave, etiqueta in PARAMETROS.items():
            valores[clave] = (
                None
                if clave == "ip" and valores["np"]
                else common.campo(
                    st.number_input,
                    etiqueta,
                    f"cls_{clave}",
                    "sucs",
                    "aashto",
                    min_value=0.0,
                    step=0.01,
                    format="%.2f",
                    value=None,
                )
            )
    return valores, dict.fromkeys(valores, "Registro manual")


def render() -> None:
    c.titulo_pagina(
        "Clasificación de suelos",
        "Aplica SUCS y AASHTO a la muestra activa. Cada sistema informa los datos que requiere.",
        "ASTM D2487 · AASHTO M 145",
    )
    c.aviso_demo()
    granulometria = resultado_actual("granulometria")
    if granulometria is not None and not granulometria.balance_cerrado:
        _mostrar_bloqueo_balance(granulometria)
        return

    manual = common.campo(
        st.checkbox,
        "Ingresar parámetros manualmente",
        "cls_manual",
        "sucs",
        "aashto",
        value=False,
        help="Use valores de la fracción que pasa 75 mm en la ficha de laboratorio de la misma muestra.",
    )
    st.caption(
        "AASHTO M 145 usa los pasantes, LL e IP al entero más cercano. En los empates se usa el entero par."
    )
    if manual:
        valores, origen = _leer_manual()
        cotas = None
    else:
        valores, origen, cotas = _leer_ensayos(granulometria)
    p4, p200 = valores["p4"], valores["p200"]
    valores.update(
        grava=100.0 - p4 if p4 is not None else None,
        arena=p4 - p200 if p4 is not None and p200 is not None else None,
        finos=p200,
    )
    origen.update(grava="100 − Pasa N° 4", arena="Pasa N° 4 − Pasa N° 200", finos=origen["p200"])
    etiquetas = {clave: dato[0] for clave, dato in PASANTES.items()}
    etiquetas.update(PARAMETROS, **FRACCIONES)
    etiquetas["np"] = "Condición no plástica"

    def fila(clave: str) -> list[object]:
        valor = valores[clave]
        if clave == "np":
            valor = "NP" if valor else "Sin declaración NP"
        return [etiquetas[clave], valor if valor is not None else "No determinable", origen[clave]]

    filas_visibles = [fila(clave) for clave in etiquetas]
    for lectura in filas_visibles:
        if isinstance(lectura[1], float):
            lectura[1] = decimal_visible(lectura[1], 2)
    st.table(
        pd.DataFrame(
            filas_visibles, columns=["Parámetro de clasificación", "Valor", "Procedencia"]
        ).astype(str),
        hide_index=True,
    )
    firma = firma_datos(manual, valores, origen, cotas)
    calcular = st.button("Clasificar suelo", key="btn_clasificar", type="primary")
    ll, ip, es_np = valores["ll"], valores["ip"], valores["np"]
    for clave, titulo, clasificador, args, kwargs, insumos in (
        (
            "sucs",
            "SUCS",
            clasificar_sucs,
            (valores["grava"], valores["arena"], p200, ll, ip),
            {"cu": valores["cu"], "cc": valores["cc"]},
            ("p4", "p200", *FRACCIONES, "cu", "cc"),
        ),
        (
            "aashto",
            "AASHTO",
            clasificar_aashto,
            (p200, valores["p40"], valores["p10"], ll, ip),
            {},
            ("p10", "p40", "p200"),
        ),
    ):
        st.subheader(titulo)
        resultado = resultado_vigente(clave, firma)
        if calcular:
            try:
                if clave == "sucs" and p4 is not None and p200 is not None and p4 < p200:
                    raise ValidacionError(
                        "El pasante N° 4 debe ser mayor o igual que el pasante N° 200."
                    )
                resultado = clasificador(*args, **kwargs, es_np=es_np)
                comprobado = cotas is not None and resultado.determinado
                if comprobado:
                    resultado = _verificar_cotas(resultado, valores, cotas)
                entradas = [
                    ["Parámetro", "Valor", "Origen"],
                    *[fila(k) for k in (*insumos, "ll", "ip", "np")],
                ]
                if comprobado:
                    entradas.append(
                        [
                            "Comprobación del intervalo N° 200",
                            "Estable" if resultado.determinado else "Indeterminada",
                            "Se verificaron las fronteras del clasificador dentro de las cotas medidas.",
                        ]
                    )
                guardar_resultado(clave, resultado, firma=firma, entradas=entradas)
            except GeoLabError as exc:
                invalidar(clave)
                c.error_calculo(exc)
                resultado = None
        if resultado is None:
            c.estado_ensayo(clave)
        else:
            st.metric("Símbolo" if clave == "sucs" else "Grupo e índice", resultado.etiqueta)
            if resultado.determinado:
                st.write(resultado.descripcion)
                if cotas is not None:
                    st.caption("Resultado estable en el intervalo del pasante a 0.075 mm.")
            elif resultado.motivo:
                st.warning(resultado.motivo)
