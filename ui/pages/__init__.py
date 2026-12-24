"""Páginas de la aplicación GeoLab Suite."""

from __future__ import annotations

from collections.abc import Callable

from ui.pages import (
    cbr,
    clasificacion,
    compresion,
    consolidacion,
    corte_directo,
    densidad_campo,
    granulometria,
    gravedad_especifica,
    humedad,
    informe,
    inicio,
    limites,
    proctor,
)
from ui.perfil import perfil_academico

PAGINAS_ACADEMICAS: dict[str, Callable[[], None]] = {
    "Inicio y estado": inicio.render,
    "1. Contenido de humedad": humedad.render,
    "2. Granulometría": granulometria.render,
    "3. Límites de Atterberg": limites.render,
    "4. Gravedad específica de sólidos": gravedad_especifica.render,
    "5. Clasificación SUCS / AASHTO": clasificacion.render,
    "Informe PDF": informe.render,
}

PAGINAS_COMPLETAS = {
    **{nombre: pagina for nombre, pagina in PAGINAS_ACADEMICAS.items() if pagina != informe.render},
    "6. Compactación Proctor": proctor.render,
    "7. Ensayo CBR": cbr.render,
    "8. Corte directo": corte_directo.render,
    "9. Compresión no confinada": compresion.render,
    "10. Consolidación unidimensional": consolidacion.render,
    "11. Densidad de campo": densidad_campo.render,
    "12. Informe PDF": informe.render,
}


def paginas_activas() -> dict[str, Callable[[], None]]:
    return PAGINAS_ACADEMICAS if perfil_academico() else PAGINAS_COMPLETAS


PAGINAS = paginas_activas()

__all__ = ["PAGINAS", "PAGINAS_COMPLETAS", "paginas_activas"]
