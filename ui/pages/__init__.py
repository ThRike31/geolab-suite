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

PAGINAS: dict[str, Callable[[], None]] = {
    "Inicio y estado": inicio.render,
    "1. Contenido de humedad": humedad.render,
    "2. Granulometría": granulometria.render,
    "3. Límites de consistencia": limites.render,
    "4. Clasificación SUCS / AASHTO": clasificacion.render,
    "5. Gravedad específica de sólidos": gravedad_especifica.render,
    "6. Compactación Proctor": proctor.render,
    "7. Ensayo CBR": cbr.render,
    "8. Corte directo": corte_directo.render,
    "9. Compresión no confinada": compresion.render,
    "10. Consolidación unidimensional": consolidacion.render,
    "11. Densidad de campo": densidad_campo.render,
    "12. Informe PDF": informe.render,
}

__all__ = ["PAGINAS"]
