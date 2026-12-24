"""Catálogos y borradores de captura del ensayo granulométrico."""

from collections import Counter
from dataclasses import dataclass, field

import pandas as pd
import streamlit as st

from core.granulometria import SERIE_FORMATO_LABORATORIO as LABORATORIO
from ui.pages import _comun as common
from ui.state import clave_widget, invalidar

ASTM = "ASTM E11 · aberturas nominales"
COLUMNAS = ["Tamiz", "Abertura (mm)", "Peso retenido (g)"]

# Las primeras diez aberturas de laboratorio son conversiones de pulgadas.
# Las restantes siguen la propuesta del formato, contrastada con el EMS.
# Las nominales proceden de la tabla 6 del manual de materiales de Arizona DOT.
CATALOGO = (
    ('3½"', 88.9, 90.0),
    ('3"', 76.2, 75.0),
    ('2½"', 63.5, 63.0),
    ('2"', 50.8, 50.0),
    ('1½"', 38.1, 37.5),
    ('1"', 25.4, 25.0),
    ('¾"', 19.05, 19.0),
    ('½"', 12.7, 12.5),
    ('⅜"', 9.525, 9.5),
    ('¼"', 6.35, 6.3),
    ("N.º 4", 4.78, 4.75),
    ("N.º 8", 2.36, 2.36),
    ("N.º 10", 2.0, 2.0),
    ("N.º 16", 1.19, 1.18),
    ("N.º 20", 0.84, 0.85),
    ("N.º 30", 0.6, 0.6),
    ("N.º 40", 0.426, 0.425),
    ("N.º 50", 0.3, 0.3),
    ("N.º 60", 0.25, 0.25),
    ("N.º 80", 0.177, 0.18),
    ("N.º 100", 0.149, 0.15),
    ("N.º 200", 0.074, 0.075),
)
HABITUALES = (1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 21)
IDS_CATALOGO = range(len(CATALOGO))
Fila = tuple[str | None, float | None, float | None]


@dataclass
class BorradorTamices:
    filas: dict[int, Fila]
    activos: set[int]
    siguiente: int = len(CATALOGO)
    revision: int = 0
    base: dict[int, Fila] = field(default_factory=dict)

    def agregar(self, fila: Fila) -> None:
        self.filas[self.siguiente] = fila
        self.activos.add(self.siguiente)
        self.siguiente += 1

    def ordenar(self) -> list[int]:
        def abertura(indice: int) -> float:
            valor = self.filas[indice][1]
            return valor if valor is not None else float("-inf")

        return sorted(sorted(self.activos), key=abertura, reverse=True)


def _nuevo(serie: str, anterior: pd.DataFrame | None) -> BorradorTamices:
    columna = 2 if serie == ASTM else 1
    filas = {i: (fila[0], fila[columna], None) for i, fila in enumerate(CATALOGO)}
    borrador = BorradorTamices(filas, set(HABITUALES))
    if anterior is not None:
        borrador.activos.clear()
        por_abertura = {fila[1]: i for i, fila in filas.items()}
        for original in common.filas(anterior):
            nombre, abertura, peso = (None if common.es_vacio(v) else v for v in original)
            indice = por_abertura.get(abertura)
            if indice is None or indice in borrador.activos:
                borrador.agregar((nombre, abertura, peso))
            else:
                borrador.filas[indice] = (nombre, abertura, peso)
                borrador.activos.add(indice)
    return borrador


def configurar_serie() -> tuple[str, BorradorTamices]:
    borradores = st.session_state.borradores
    if "gran_series" not in borradores:
        anterior = borradores.pop("granulometria", None)
        if anterior is None and st.session_state.modo_demo:
            anterior = common.demo.granulometria()
        borradores["gran_series"] = {
            LABORATORIO: _nuevo(LABORATORIO, None),
            ASTM: _nuevo(ASTM, anterior),
        }
        if anterior is not None:
            borradores["gran_serie"] = ASTM
    clave = clave_widget("gran_serie")
    if clave not in st.session_state:
        st.session_state[clave] = borradores.get("gran_serie", LABORATORIO)
    serie = st.selectbox(
        "Serie de tamices",
        (LABORATORIO, ASTM),
        key=clave,
        on_change=invalidar,
        args=("granulometria",),
    )
    borradores["gran_serie"] = serie
    st.caption(
        "Aberturas del formato de laboratorio. Revise los valores de su registro."
        if serie == LABORATORIO
        else "Aberturas nominales ASTM E11. Revise los valores de su registro."
    )
    return serie, borradores["gran_series"][serie]


def _seleccionar(borrador: BorradorTamices, clave: str, indices=None) -> None:
    elegidos = set(st.session_state[clave] if indices is None else indices)
    if elegidos != borrador.activos:
        borrador.activos = elegidos
        borrador.revision += 1
        invalidar("granulometria")
    if indices is not None:
        st.session_state[clave] = borrador.ordenar()


def _editar(borrador: BorradorTamices, clave: str, seleccion: str) -> None:
    cambios = st.session_state[clave]
    indices = list(borrador.base)
    for posicion, (indice, base) in enumerate(borrador.base.items()):
        valores = cambios["edited_rows"].get(posicion, {})
        borrador.filas[indice] = tuple(
            valores.get(columna, valor) for columna, valor in zip(COLUMNAS, base, strict=True)
        )
    for posicion in cambios["deleted_rows"]:
        indice = indices[posicion]
        borrador.activos.remove(indice)
        if indice not in IDS_CATALOGO:
            del borrador.filas[indice]
    for valores in cambios["added_rows"]:
        fila = tuple(valores.get(columna) for columna in COLUMNAS)
        if any(not common.es_vacio(valor) for valor in fila):
            borrador.agregar(fila)
    if indices != borrador.ordenar():
        borrador.revision += 1
    st.session_state[seleccion] = borrador.ordenar()
    invalidar("granulometria")


def editor_tamices(serie: str, borrador: BorradorTamices) -> list[Fila]:
    st.subheader("Tamices utilizados")
    prefijo = "gran_lab" if serie == LABORATORIO else "gran_astm"
    seleccion = clave_widget(f"{prefijo}_seleccion")
    if seleccion not in st.session_state:
        st.session_state[seleccion] = borrador.ordenar()

    def opcion(indice: int) -> str:
        nombre, abertura, _ = borrador.filas[indice]
        etiqueta = nombre or "Sin denominación"
        medida = f"{abertura:.3f} mm" if abertura is not None else "sin abertura"
        return f"{etiqueta} · {medida}"

    opciones = {indice: opcion(indice) for indice in borrador.filas}
    frecuencia = Counter(opciones.values())
    desplegable, cuenta = st.columns([1, 3], vertical_alignment="center")
    with desplegable.popover("Seleccionar tamices", width="stretch"):
        st.multiselect(
            "Tamices activos",
            options=list(opciones),
            format_func=lambda indice: (
                f"{opciones[indice]} · fila {indice + 1}"
                if frecuencia[opciones[indice]] > 1
                else opciones[indice]
            ),
            key=seleccion,
            on_change=_seleccionar,
            args=(borrador, seleccion),
        )
        for etiqueta, indices, accion in (
            ("Seleccionar todos", tuple(borrador.filas), "todos"),
            ("Selección habitual", HABITUALES, "habitual"),
            ("Limpiar selección", (), "limpiar"),
        ):
            st.button(
                etiqueta,
                key=clave_widget(f"{prefijo}_{accion}"),
                on_click=_seleccionar,
                args=(borrador, seleccion, indices),
                width="stretch",
            )
    activos_catalogo = len(borrador.activos.intersection(IDS_CATALOGO))
    personalizados = len(borrador.activos) - activos_catalogo
    cuenta.caption(
        f"{activos_catalogo} de {len(CATALOGO)} tamices del catálogo activos"
        + (f" · {personalizados} personalizados" if personalizados else "")
    )
    st.caption(
        "Ingrese 0 si la pesada dio cero. Un campo vacío queda pendiente. "
        "Desactive los tamices que no utilizó. Cada serie conserva su propio borrador."
    )
    st.subheader("Masas retenidas")
    st.caption(
        "Agregue una fila para incorporar un tamiz personalizado. Al quitar una fila del "
        "catálogo, puede recuperarla desde el selector con su pesada."
    )
    clave = clave_widget(f"{prefijo}_editor_{borrador.revision}")
    if clave not in st.session_state:
        borrador.base = {i: borrador.filas[i] for i in borrador.ordenar()}
    tabla = pd.DataFrame(list(borrador.base.values()), columns=COLUMNAS).astype(
        {COLUMNAS[0]: "object", COLUMNAS[1]: "float64", COLUMNAS[2]: "float64"}
    )
    st.data_editor(
        tabla,
        key=clave,
        num_rows="dynamic",
        width="stretch",
        height=min(420, 70 + 35 * len(tabla)),
        hide_index=True,
        column_config={
            COLUMNAS[0]: st.column_config.TextColumn(width="medium"),
            COLUMNAS[1]: st.column_config.NumberColumn(format="%.3f"),
            COLUMNAS[2]: st.column_config.NumberColumn(format="%.2f"),
        },
        on_change=_editar,
        args=(borrador, clave, seleccion),
    )
    return [borrador.filas[i] for i in borrador.ordenar()]
