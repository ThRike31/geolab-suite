"""Componentes reutilizables de la interfaz GeoLab."""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence

import pandas as pd
import streamlit as st

from utils.excepciones import GeoLabError


def cabecera() -> None:
    """Banner principal con identidad GeoLab (HTML constante)."""
    st.markdown(
        """
        <div class="geolab-banner">
          <div class="geolab-kicker">Laboratorio de mecánica de suelos</div>
          <h1>GeoLab Suite</h1>
          <p>Procesamiento geotécnico trazable · Cálculo, validación y reporte en una sola sesión</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def titulo_pagina(titulo: str, descripcion: str, norma: str | None = None) -> None:
    st.title(titulo)
    st.caption(descripcion)
    if norma:
        from html import escape

        st.markdown(f'<span class="geolab-pill">{escape(norma)}</span>', unsafe_allow_html=True)


def aviso_demo() -> None:
    if st.session_state.get("modo_demo", False):
        st.warning(
            "Modo demostración activo: los valores precargados son ficticios y no deben "
            "usarse para diseño ni informes reales."
        )


def advertencias(lista: Sequence[str] | Iterable[str]) -> None:
    elementos = [str(x) for x in lista if str(x).strip()]
    if not elementos:
        return
    for texto in elementos:
        st.warning(texto)


def error_calculo(exc: Exception) -> None:
    """Muestra un error de negocio sin exponer trazas internas."""
    if isinstance(exc, GeoLabError):
        st.error(str(exc))
    else:
        st.error("No fue posible completar el cálculo. Verifique los datos e intente de nuevo.")


def tabla(df: pd.DataFrame, *, altura: int | str = "content") -> None:
    st.dataframe(df, width="stretch", hide_index=True, height=altura)


def metrica_fila(valores: Sequence[tuple[str, str]], *, columnas: int | None = None) -> None:
    """Muestra métricas en una fila con cantidad de columnas controlada."""
    if not valores:
        return
    columnas = columnas or len(valores)
    cols = st.columns(columnas)
    for indice, (etiqueta, valor) in enumerate(valores):
        cols[indice % columnas].metric(etiqueta, valor)


def mostrar_figura(png: bytes | None, caption: str | None = None) -> None:
    if png:
        st.image(png, caption=caption, width="stretch")


def estado_ensayo(clave: str) -> None:
    meta = st.session_state.get("meta_resultados", {}).get(clave)
    if meta:
        fecha = str(meta.get("fecha", "")).replace("T", " ")
        demo = " · demostración" if meta.get("modo_demo") else ""
        st.caption(f"Resultado vigente · {fecha}{demo}")
    else:
        st.caption("Sin resultado vigente para los datos actuales.")


def dataframe_limpio(df: pd.DataFrame) -> pd.DataFrame:
    """Elimina filas completamente vacías y normaliza columnas."""
    limpio = df.copy()
    limpio = limpio.dropna(how="all")
    return limpio


def valores_numericos(serie: pd.Series) -> list[float]:
    """Convierte una columna a números, omitiendo vacíos; NaN se rechaza después."""
    resultado: list[float] = []
    for valor in serie.tolist():
        if valor is None or (isinstance(valor, float) and math.isnan(valor)):
            continue
        if isinstance(valor, str) and not valor.strip():
            continue
        resultado.append(float(valor))
    return resultado


def filas_no_vacias(df: pd.DataFrame) -> list[list[object]]:
    return [
        fila for fila in df.itertuples(index=False, name=None) if any(str(v).strip() for v in fila)
    ]


def boton_calcular(texto: str, *, key: str, tipo: str = "primary") -> bool:
    return st.button(texto, key=key, type=tipo)
