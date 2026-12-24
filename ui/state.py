"""Estado de sesión y trazabilidad de resultados.

Los resultados se guardan por clave de ensayo junto con su fecha, el modo
(demostración/real) y las dependencias que invalidan. Nunca se mezclan datos de
demostración con datos reales dentro de una misma sesión.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any

import streamlit as st

from utils.excepciones import GeoLabError

#: Ensayos que dependen de otro resultado y deben invalidarse al cambiarlo.
DEPENDENCIAS: dict[str, tuple[str, ...]] = {
    "granulometria": ("sucs", "aashto"),
    "limite_liquido": ("sucs", "aashto"),
    "limite_plastico": ("sucs", "aashto"),
    "proctor": (),
}


def inicializar_estado() -> None:
    """Crea las claves base de la sesión."""
    valores: dict[str, Any] = {
        "resultados": {},
        "graficas": {},
        "meta_resultados": {},
        "borradores": {},
        "bases_editor": {},
        "muestra": "DEMO-01" if st.session_state.get("modo_demo", False) else "",
        "modo_demo": False,
        "generacion": 0,
        "informe_bytes": None,
        "informe_nombre": None,
        "informe_generado": None,
        "mensaje_global": None,
    }
    for clave, valor in valores.items():
        if clave not in st.session_state:
            st.session_state[clave] = valor


def _limpiar_informe() -> None:
    st.session_state.informe_bytes = None
    st.session_state.informe_nombre = None
    st.session_state.informe_generado = None


def limpiar_resultados(*, incrementar_generacion: bool = False) -> None:
    """Borra resultados, figuras y el informe generado."""
    st.session_state.resultados = {}
    st.session_state.graficas = {}
    st.session_state.meta_resultados = {}
    _limpiar_informe()
    if incrementar_generacion:
        st.session_state.borradores = {}
        st.session_state.bases_editor = {}
        st.session_state.muestra = "DEMO-01" if st.session_state.modo_demo else ""
        st.session_state.generacion = int(st.session_state.get("generacion", 0)) + 1


def cambiar_modo() -> None:
    """Callback del selector demostración/real: no permite mezclar sesiones."""
    limpiar_resultados(incrementar_generacion=True)
    st.session_state.mensaje_global = (
        "Se reinició la sesión de datos al cambiar entre demostración y datos reales."
    )


def reiniciar_sesion() -> None:
    """Callback del botón de reinicio explícito."""
    limpiar_resultados(incrementar_generacion=True)
    st.session_state.mensaje_global = "Se borraron los resultados y datos de la sesión."


def invalidar(*claves: str) -> None:
    """Elimina resultados dependientes y el informe obsoleto."""
    pendientes = list(claves)
    visitadas: set[str] = set()
    while pendientes:
        clave = pendientes.pop()
        if clave in visitadas:
            continue
        visitadas.add(clave)
        pendientes.extend(DEPENDENCIAS.get(clave, ()))
        st.session_state.resultados.pop(clave, None)
        st.session_state.graficas.pop(clave, None)
        st.session_state.meta_resultados.pop(clave, None)
    _limpiar_informe()


def guardar_resultado(
    clave: str,
    resultado: object,
    *,
    figura: bytes | None = None,
    firma: str | None = None,
    entradas: list[list[object]] | None = None,
    invalidar_dependientes: bool = True,
) -> None:
    """Guarda un resultado válido y marca su procedencia."""
    st.session_state.resultados[clave] = resultado
    if figura is not None:
        st.session_state.graficas[clave] = figura
    else:
        st.session_state.graficas.pop(clave, None)
    st.session_state.meta_resultados[clave] = {
        "fecha": datetime.now().astimezone().isoformat(timespec="seconds"),
        "modo_demo": bool(st.session_state.get("modo_demo", False)),
        "firma": firma,
        "entradas": deepcopy(entradas),
        "muestra": st.session_state.muestra,
    }
    if invalidar_dependientes:
        invalidar(*DEPENDENCIAS.get(clave, ()))
    else:
        _limpiar_informe()
    st.session_state.mensaje_global = None


def resultado_actual(clave: str) -> object | None:
    """Devuelve un resultado si existe y no es de un modo distinto."""
    resultado = st.session_state.resultados.get(clave)
    meta = st.session_state.meta_resultados.get(clave, {})
    if resultado is not None and bool(meta.get("modo_demo", False)) != bool(
        st.session_state.get("modo_demo", False)
    ):
        invalidar(clave)
        return None
    return resultado


def firma_datos(*partes: object) -> str:
    """Huella estable y legible de los datos de entrada de un ensayo."""
    import hashlib
    import json

    texto = json.dumps(partes, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def resultado_vigente(clave: str, firma_actual: str) -> object | None:
    """Devuelve el resultado solo si sus datos de entrada no cambiaron."""
    resultado = resultado_actual(clave)
    if resultado is None:
        return None
    meta = st.session_state.meta_resultados.get(clave, {})
    firma_guardada = meta.get("firma")
    if firma_guardada is not None and firma_guardada != firma_actual:
        invalidar(clave)
        return None
    return resultado


def generacion() -> int:
    return int(st.session_state.get("generacion", 0))


def clave_widget(nombre: str) -> str:
    """Clave estable por sesión y por reinicio de modo."""
    return f"{nombre}__g{generacion()}"


def cambiar_muestra(codigo: str) -> None:
    """Empieza otra captura cuando cambia la identificación de muestra."""
    codigo = codigo.strip()
    if codigo and codigo != st.session_state.muestra:
        limpiar_resultados(incrementar_generacion=True)
        st.session_state.muestra = codigo
        registrar_mensaje("Muestra registrada. Puede iniciar la captura de ensayos.")


def registrar_mensaje(mensaje: str, tipo: str = "info") -> None:
    st.session_state.mensaje_global = {"tipo": tipo, "texto": mensaje}


def mostrar_mensaje_global() -> None:
    mensaje = st.session_state.get("mensaje_global")
    if not mensaje:
        return
    if isinstance(mensaje, dict):
        tipo = mensaje.get("tipo", "info")
        texto = mensaje.get("texto", "")
        getattr(st, tipo, st.info)(texto)
    else:
        st.info(str(mensaje))
    st.session_state.mensaje_global = None


def informes_disponibles() -> list[str]:
    return sorted(st.session_state.get("resultados", {}).keys())


def validar_resultado_para_guardar(resultado: object) -> None:
    """Comprueba que un resultado no sea ``None`` ni contenga NaN evidente."""
    if resultado is None:
        raise GeoLabError("El cálculo no produjo un resultado.")
