"""Pruebas de integración de las gráficas PNG.

Se comprueba que cada figura se serializa como PNG válido y que no quedan
figuras de Matplotlib abiertas (fuga de memoria en sesiones largas).
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import pytest

from services import graficas
from services.graficas import (
    grafica_carta_plasticidad,
    grafica_cbr,
    grafica_compresion,
    grafica_consolidacion,
    grafica_corte_directo,
    grafica_densidad_campo,
    grafica_granulometria,
    grafica_limite_liquido,
    grafica_proctor,
)
from tests.integration.test_informe_pdf import _resultados_completos

pytestmark = pytest.mark.integration

PNG = b"\x89PNG\r\n\x1a\n"


@pytest.fixture()
def resultados() -> dict[str, object]:
    return _resultados_completos()


def _comprobar(png: bytes | None) -> None:
    assert png is not None
    assert png.startswith(PNG)
    assert len(png) > 1_000
    assert plt.get_fignums() == []


def test_granulometria(resultados) -> None:
    _comprobar(grafica_granulometria(resultados["granulometria"]))


def test_curva_granulometrica_invertida_con_fracciones_en_la_figura(resultados, monkeypatch):
    resultado = resultados["granulometria"]
    exportar = graficas._a_png

    def revisar(fig):
        curva, pie = fig.axes
        assert curva.get_xscale() == "log"
        mayor, menor = curva.get_xlim()
        assert menor < min(p.abertura_mm for p in resultado.puntos)
        assert mayor > max(p.abertura_mm for p in resultado.puntos)
        assert curva.get_ylim() == (0, 100)
        assert len(curva.xaxis.get_minorticklocs()) > 0
        assert list(curva.lines[0].get_xdata()) == [p.abertura_mm for p in resultado.puntos]
        celdas = pie.tables[0].get_celld()
        assert [celdas[0, i].get_text().get_text() for i in range(3)] == [
            "GRAVA (%)",
            "ARENA (%)",
            "FINOS (%)",
        ]
        assert [celdas[1, i].get_text().get_text() for i in range(3)] == [
            f"{valor:.2f}" for valor in resultado.fracciones_experimentales
        ]
        return exportar(fig)

    monkeypatch.setattr(graficas, "_a_png", revisar)
    _comprobar(grafica_granulometria(resultado))


def test_limite_liquido(resultados) -> None:
    ll = resultados["limite_liquido"]
    puntos = list(ll.puntos)
    _comprobar(grafica_limite_liquido(puntos, ll.limite_liquido_pct, ll.pendiente, ll.intercepto))


def test_plasticidad() -> None:
    _comprobar(grafica_carta_plasticidad(43.4, 20.8))


def test_proctor(resultados) -> None:
    _comprobar(grafica_proctor(resultados["proctor"]))


def test_cbr(resultados) -> None:
    _comprobar(grafica_cbr([resultados["cbr"]]))


def test_corte_directo(resultados) -> None:
    _comprobar(grafica_corte_directo(resultados["corte_directo"]))


def test_compresion(resultados) -> None:
    _comprobar(grafica_compresion(resultados["compresion"]))


def test_consolidacion(resultados) -> None:
    _comprobar(grafica_consolidacion(resultados["consolidacion"]))


def test_densidad_campo(resultados) -> None:
    _comprobar(grafica_densidad_campo(resultados["densidad_campo"]))


def test_granulometria_con_un_solo_punto_no_grafica(resultados) -> None:
    from core.granulometria import calcular_granulometria

    r = calcular_granulometria(1000.0, [("N° 4", 4.75, 100.0)])
    assert grafica_granulometria(r) is None
    assert plt.get_fignums() == []


def test_cbr_vacio_no_grafica() -> None:
    assert grafica_cbr([]) is None
    assert plt.get_fignums() == []


def test_limite_liquido_con_un_punto_no_grafica() -> None:
    assert grafica_limite_liquido([(25, 30.0)], 30.0, 1.0, 2.0) is None
    assert plt.get_fignums() == []
