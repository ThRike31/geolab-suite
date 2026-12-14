"""Pruebas de humo de la aplicación Streamlit con ``AppTest``.

Cada página se ejecuta en una sesión aislada. No se valida el diseño visual
(no es verificable de forma fiable), sino que el enrutado carga cada módulo sin
excepciones y que la página de inicio muestra la identidad de GeoLab.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from ui.pages import PAGINAS

pytestmark = pytest.mark.integration

NOMBRES = list(PAGINAS)
APP = Path(__file__).resolve().parents[2] / "app.py"


def _app(pagina: str | None = None) -> AppTest:
    at = AppTest.from_file(str(APP), default_timeout=60)
    if pagina is not None:
        at.session_state["pagina_actual"] = pagina
    at.run()
    return at


def test_inicio_carga_sin_excepciones() -> None:
    at = _app()
    assert not at.exception
    texto = " ".join(bloque.value for bloque in at.markdown)
    assert "GeoLab" in texto


@pytest.mark.parametrize("pagina", NOMBRES)
def test_cada_pagina_carga_sin_excepciones(pagina: str) -> None:
    at = _app(pagina)
    assert not at.exception, f"La página {pagina!r} lanzó: {at.exception}"
    assert at.session_state["pagina_actual"] == pagina


def test_modo_demo_activa_sin_excepciones() -> None:
    at = AppTest.from_file(str(APP), default_timeout=60)
    at.session_state["modo_demo"] = True
    at.run()
    assert not at.exception
    assert at.session_state["modo_demo"] is True
