"""Motor de cálculo geotécnico de GeoLab Suite.

Este paquete es independiente de Streamlit: todas las funciones reciben datos
explícitos y devuelven resultados tipados. Los módulos de interfaz y de
reportes consumen estos resultados, nunca al revés.
"""

from __future__ import annotations

__all__ = [
    "atterberg",
    "cbr",
    "clasificacion",
    "compresion",
    "consolidacion",
    "corte_directo",
    "densidad_campo",
    "granulometria",
    "gravedad_especifica",
    "humedad",
    "proctor",
]
