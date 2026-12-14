"""Banco de medición reproducible para GeoLab Suite.

Uso::

    python scripts/benchmark.py

Mide, en el equipo local, el costo del motor de cálculo, de cada gráfica y de
la generación del informe PDF. No es una comparación contra otra versión: la
versión original no tenía un motor desacoplado ejecutable fuera de Streamlit.
"""

from __future__ import annotations

import math
import statistics
import sys
import time
from collections.abc import Callable
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from core.atterberg import calcular_limite_liquido, calcular_limite_plastico
from core.cbr import calcular_molde_cbr
from core.clasificacion import clasificar_aashto, clasificar_sucs
from core.compresion import calcular_compresion
from core.consolidacion import calcular_consolidacion
from core.corte_directo import calcular_corte_directo
from core.densidad_campo import calcular_densidad_campo
from core.granulometria import calcular_granulometria
from core.gravedad_especifica import calcular_gravedad_especifica
from core.humedad import calcular_humedad
from core.proctor import calcular_proctor
from services.graficas import (
    grafica_cbr,
    grafica_compresion,
    grafica_consolidacion,
    grafica_corte_directo,
    grafica_densidad_campo,
    grafica_granulometria,
    grafica_limite_liquido,
    grafica_plasticidad,
    grafica_proctor,
)
from services.reportes import MetadatosInforme, generar_informe_pdf


def resultados() -> dict[str, object]:
    humedad = calcular_humedad(
        [
            {"id": "M-1", "mc": 20, "mcms": 120, "mcds": 100},
            {"id": "M-2", "mc": 20, "mcms": 123, "mcds": 102.4},
        ]
    )
    granulometria = calcular_granulometria(
        1000.0,
        [
            ('3/8"', 9.5, 100.0),
            ("N° 4", 4.75, 100.0),
            ("N° 40", 0.425, 200.0),
            ("N° 200", 0.075, 300.0),
        ],
    )
    ll = calcular_limite_liquido([(10, 48.2), (20, 44.9), (30, 42.7), (40, 41.0)])
    lp = calcular_limite_plastico([22.0, 22.6, 23.1])
    sucs = clasificar_sucs(10, 20, 70, ll.limite_liquido_pct, lp.limite_plastico_pct)
    aashto = clasificar_aashto(30, 60, 90, ll.limite_liquido_pct, lp.limite_plastico_pct)
    gs = calcular_gravedad_especifica(50.0, 650.0, 681.0, 20.0)
    proctor = calcular_proctor(
        [8, 11, 14, 17, 20],
        [g * 1.1 for g in (1.62, 1.755, 1.80, 1.755, 1.62)],
        gravedad_especifica=2.65,
    )
    cbr = calcular_molde_cbr(
        [0.0, 0.05, 0.10, 0.15, 0.20, 0.30],
        [0.0, 100.0, 200.0, 300.0, 400.0, 600.0],
        golpes=56,
        densidad_seca_g_cm3=1.85,
    )
    corte = calcular_corte_directo(
        [0.5, 1.0, 1.5, 2.0], [t * 100.0 for t in (0.49, 0.78, 1.07, 1.35)], area_cm2=100.0
    )
    compresion = calcular_compresion(
        2.0 * math.sqrt(100.0 / math.pi), 10.0, [0.0, 5.0, 10.0, 15.0], [0.0, 120.0, 260.0, 180.0]
    )
    consolidacion = calcular_consolidacion(
        20.0,
        1.0,
        [0.5, 1.0, 2.0, 1.0, 0.5],
        [2.0, 4.0, 6.0, 5.5, 5.0],
        ["Carga", "Carga", "Carga", "Descarga", "Descarga"],
    )
    densidad = calcular_densidad_campo(6500.0, 3200.0, 720.0, 1.42, 3850.0, 12.5, mdd_g_cm3=1.85)
    return {
        "humedad": humedad,
        "granulometria": granulometria,
        "limite_liquido": ll,
        "limite_plastico": lp,
        "sucs": sucs,
        "aashto": aashto,
        "gravedad_especifica": gs,
        "proctor": proctor,
        "cbr": cbr,
        "corte_directo": corte,
        "compresion": compresion,
        "consolidacion": consolidacion,
        "densidad_campo": densidad,
    }


def generadores_figuras(r: dict[str, object]) -> dict[str, Callable[[], object]]:
    ll = r["limite_liquido"]
    return {
        "granulometria": lambda: grafica_granulometria(r["granulometria"]),
        "limite_liquido": lambda: grafica_limite_liquido(
            list(ll.puntos), ll.limite_liquido_pct, ll.pendiente, ll.intercepto
        ),
        "plasticidad": lambda: grafica_plasticidad(ll.limite_liquido_pct, 20.8),
        "proctor": lambda: grafica_proctor(r["proctor"]),
        "cbr": lambda: grafica_cbr([r["cbr"]]),
        "corte_directo": lambda: grafica_corte_directo(r["corte_directo"]),
        "compresion": lambda: grafica_compresion(r["compresion"]),
        "consolidacion": lambda: grafica_consolidacion(r["consolidacion"]),
        "densidad_campo": lambda: grafica_densidad_campo(r["densidad_campo"]),
    }


def figuras(r: dict[str, object]) -> dict[str, bytes]:
    salida: dict[str, bytes] = {}
    for nombre, generar in generadores_figuras(r).items():
        png = generar()
        salida[nombre] = png if isinstance(png, bytes) else b""
    return salida


def medir(
    nombre: str, funcion: Callable[[], object], repeticiones: int, calentamiento: int = 1
) -> None:
    for _ in range(calentamiento):
        funcion()
    tiempos: list[float] = []
    for _ in range(repeticiones):
        inicio = time.perf_counter()
        funcion()
        tiempos.append((time.perf_counter() - inicio) * 1000.0)
    print(
        f"{nombre:<28} n={repeticiones:<3} "
        f"mediana={statistics.median(tiempos):8.2f} ms  "
        f"mín={min(tiempos):8.2f} ms  máx={max(tiempos):8.2f} ms"
    )


def main() -> None:
    r = resultados()
    f = figuras(r)
    metadatos = MetadatosInforme(proyecto="Banco de medición", muestra="M-1")
    medir("motor completo", resultados, 200)
    for nombre, generar in generadores_figuras(r).items():
        medir(f"gráfica {nombre}", generar, 20)
    medir("informe PDF con 13 resultados", lambda: generar_informe_pdf(metadatos, r), 5)
    medir("informe PDF con 9 figuras", lambda: generar_informe_pdf(metadatos, r, f), 5)

    inicio = time.perf_counter()
    pdf = generar_informe_pdf(metadatos, r, f)
    duracion = (time.perf_counter() - inicio) * 1000.0
    print(f"\nPDF final: {len(pdf):,} bytes en {duracion:.1f} ms")
    assert pdf.startswith(b"%PDF")


if __name__ == "__main__":
    main()
