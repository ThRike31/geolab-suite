"""Ayudas compartidas por las páginas de ensayos."""

from __future__ import annotations

import math
from typing import Any

import pandas as pd
import streamlit as st

from ui import demo as demo  # reexportado: las páginas usan ``common.demo``
from ui.state import clave_widget, firma_datos, invalidar


def dataframe_vacio(columnas: list[str], *, filas: int = 1) -> pd.DataFrame:
    datos = {columna: [None] * filas for columna in columnas}
    return pd.DataFrame(datos)


def editor(
    nombre: str,
    columnas: list[str],
    demo_df: pd.DataFrame,
    *,
    num_rows: str = "dynamic",
    altura: int | str | None = None,
    invalidar_claves: tuple[str, ...] | None = None,
    vacio_df: pd.DataFrame | None = None,
    column_config: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Editor persistente con una plantilla de captura y datos de demostración.

    Si se indican ``invalidar_claves``, cualquier edición descarta los resultados
    derivados para que nunca se muestre un cálculo obsoleto.
    """
    modo_demo = bool(st.session_state.get("modo_demo", False))
    if modo_demo:
        inicial = demo_df
    elif vacio_df is not None:
        inicial = vacio_df
    else:
        inicial = dataframe_vacio(columnas)
    estado = st.session_state
    clave = clave_widget(nombre)
    if clave not in estado or nombre not in estado.bases_editor:
        estado.bases_editor[nombre] = estado.borradores.get(nombre, inicial)
    # Streamlit aplica los cambios acumulados del widget sobre la misma base.
    editado = st.data_editor(
        estado.bases_editor[nombre],
        key=clave,
        num_rows=num_rows,
        width="stretch",
        height=altura if altura is not None else "content",
        hide_index=True,
        column_config=column_config,
        on_change=invalidar if invalidar_claves else None,
        args=invalidar_claves,
    )
    estado.borradores[nombre] = editado
    return editado


def registros(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Convierte un DataFrame en registros, omitiendo filas vacías."""
    salida: list[dict[str, Any]] = []
    for fila in df.to_dict(orient="records"):
        if all(_vacio(valor) for valor in fila.values()):
            continue
        salida.append(fila)
    return salida


def filas(df: pd.DataFrame) -> list[tuple[Any, ...]]:
    return [
        tuple(fila)
        for fila in df.itertuples(index=False, name=None)
        if not all(_vacio(valor) for valor in fila)
    ]


def es_vacio(valor: object) -> bool:
    if valor is None:
        return True
    if isinstance(valor, str):
        return not valor.strip()
    if isinstance(valor, float):
        return math.isnan(valor)
    return False


_vacio = es_vacio


def firma(df: pd.DataFrame, *extras: object) -> str:
    return firma_datos(registros(df), *extras)


def firma_lista(valores: list[object], *extras: object) -> str:
    return firma_datos(valores, *extras)


def demo_o(valor_demo: object, valor_real: object) -> object:
    return valor_demo if st.session_state.get("modo_demo", False) else valor_real


def campo(widget, etiqueta: str, nombre: str, *claves_resultado: str, **opciones):
    """Control cuyo borrador sobrevive a la navegación entre páginas."""
    estado = st.session_state
    opciones["value"] = estado.borradores.get(nombre, opciones.get("value"))
    valor = widget(
        etiqueta,
        key=clave_widget(nombre),
        on_change=invalidar,
        args=claves_resultado,
        **opciones,
    )
    estado.borradores[nombre] = valor
    return valor


def valor_inicial(clave: str, demo: object, real: object = 0.0) -> object:
    """Valor inicial de un control sin pisar lo que el usuario ya escribió."""
    estado = st.session_state
    if clave in estado:
        return estado[clave]
    return demo if estado.get("modo_demo", False) else real


def nota_metodo(texto: str) -> None:
    with st.expander("Criterio de cálculo y validaciones"):
        st.markdown(texto)


def resultados_previos(clave: str) -> object | None:
    return st.session_state.get("resultados", {}).get(clave)


def figuras_previas(clave: str) -> bytes | None:
    return st.session_state.get("graficas", {}).get(clave)
