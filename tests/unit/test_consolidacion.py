"""Pruebas de consolidación unidimensional (ASTM D2435).

Con H0 = 20 mm y e0 = 1.0, la relación de vacíos es ``e = 1 − Δh/10``.
"""

from __future__ import annotations

import math

import pytest

from core.consolidacion import _compresibilidad, calcular_consolidacion
from utils.excepciones import CalculoInvalidoError, DatosInsuficientesError, ValidacionError

PRESIONES = [0.5, 1.0, 2.0, 1.0, 0.5]
DEFORMACIONES = [2.0, 4.0, 6.0, 5.5, 5.0]
FASES = ["Carga", "Carga", "Carga", "Descarga", "Descarga"]


def test_cc_cs_y_relaciones_de_vacios() -> None:
    r = calcular_consolidacion(20.0, 1.0, PRESIONES, DEFORMACIONES, FASES)
    # e = 1 − Δh/10 → [0.8, 0.6, 0.4, 0.45, 0.5]
    assert [p.relacion_vacios for p in r.puntos] == pytest.approx([0.8, 0.6, 0.4, 0.45, 0.5])
    # Cc = −(0.4 − 0.6)/(log10(2) − log10(1)) = 0.2/log10(2).
    assert r.cc == pytest.approx(0.2 / math.log10(2.0))
    # Cs = −(0.5 − 0.45)/(log10(0.5) − log10(1)) = 0.05/log10(2).
    assert r.cs == pytest.approx(0.05 / math.log10(2.0))
    assert r.compresibilidad == "Alta compresibilidad"
    assert r.motivo_cs is None


def test_sin_descarga_cs_no_es_determinable() -> None:
    r = calcular_consolidacion(
        20.0,
        1.0,
        [0.5, 1.0, 2.0],
        [2.0, 4.0, 6.0],
        ["Carga", "Carga", "Carga"],
    )
    assert r.cs is None
    assert r.motivo_cs is not None
    assert any("no es determinable" in a for a in r.advertencias)


def test_un_solo_punto_de_descarga_no_basta() -> None:
    r = calcular_consolidacion(
        20.0,
        1.0,
        [0.5, 1.0, 2.0, 1.0],
        [2.0, 4.0, 6.0, 5.5],
        ["Carga", "Carga", "Carga", "Descarga"],
    )
    assert r.cs is None


def test_cs_mayor_que_cc_genera_advertencia() -> None:
    r = calcular_consolidacion(
        20.0,
        1.0,
        [0.5, 1.0, 2.0, 1.0, 0.5],
        [2.0, 2.1, 2.2, 1.0, 0.5],
        ["Carga", "Carga", "Carga", "Descarga", "Descarga"],
    )
    assert r.cs is not None
    assert r.cs > r.cc * 1.5
    assert any("mayor que Cc" in a for a in r.advertencias)


def test_dos_puntos_de_carga_generan_advertencia() -> None:
    r = calcular_consolidacion(
        20.0,
        1.0,
        [0.5, 1.0],
        [2.0, 4.0],
        ["Carga", "Carga"],
    )
    assert any("dos puntos de carga" in a for a in r.advertencias)


def test_menos_de_dos_puntos() -> None:
    with pytest.raises(DatosInsuficientesError, match="al menos dos"):
        calcular_consolidacion(20.0, 1.0, [1.0], [2.0], ["Carga"])


def test_sin_puntos_de_carga() -> None:
    with pytest.raises(DatosInsuficientesError, match="No hay puntos de carga"):
        calcular_consolidacion(20.0, 1.0, [1.0, 2.0], [2.0, 3.0], ["Descarga", "Descarga"])


def test_fase_invalida() -> None:
    with pytest.raises(ValidacionError, match="fase"):
        calcular_consolidacion(20.0, 1.0, [1.0, 2.0], [2.0, 3.0], ["Carga", "Reposo"])


def test_presiones_de_carga_no_crecientes() -> None:
    with pytest.raises(ValidacionError, match="estrictamente crecientes"):
        calcular_consolidacion(20.0, 1.0, [0.5, 1.0, 0.5], [2.0, 3.0, 4.0], ["Carga"] * 3)


def test_relacion_de_vacios_creciente_en_carga() -> None:
    with pytest.raises(CalculoInvalidoError, match="disminuir"):
        calcular_consolidacion(20.0, 1.0, [0.5, 1.0, 2.0], [2.0, 1.0, 0.0], ["Carga"] * 3)


def test_relacion_de_vacios_no_positiva() -> None:
    with pytest.raises(CalculoInvalidoError, match="≤ 0"):
        calcular_consolidacion(20.0, 1.0, [1.0, 2.0, 3.0], [5.0, 10.0, 15.0], ["Carga"] * 3)


def test_bloque_de_carga_no_continuo() -> None:
    with pytest.raises(ValidacionError, match="bloque continuo"):
        calcular_consolidacion(
            20.0,
            1.0,
            [1.0, 2.0, 3.0],
            [1.0, 2.0, 3.0],
            ["Carga", "Descarga", "Carga"],
        )


def test_presiones_no_positivas() -> None:
    with pytest.raises(ValidacionError, match="positivas"):
        calcular_consolidacion(20.0, 1.0, [0.0, 1.0], [2.0, 3.0], ["Carga", "Carga"])


def test_deformacion_negativa() -> None:
    with pytest.raises(ValidacionError, match="negativa"):
        calcular_consolidacion(20.0, 1.0, [1.0, 2.0], [-1.0, 3.0], ["Carga", "Carga"])


def test_relacion_inicial_fuera_de_rango() -> None:
    with pytest.raises(ValidacionError, match="0.1 y 5.0"):
        calcular_consolidacion(20.0, 6.0, [1.0, 2.0], [2.0, 3.0], ["Carga", "Carga"])


def test_longitudes_distintas() -> None:
    with pytest.raises(ValidacionError, match="misma longitud"):
        calcular_consolidacion(20.0, 1.0, [1.0, 2.0], [2.0], ["Carga", "Carga"])


@pytest.mark.parametrize(
    ("cc", "esperado"),
    [
        (0.10, "Baja compresibilidad"),
        (0.30, "Media compresibilidad"),
        (0.40, "Alta compresibilidad"),
    ],
)
def test_tabla_de_compresibilidad(cc: float, esperado: str) -> None:
    assert _compresibilidad(cc) == esperado
