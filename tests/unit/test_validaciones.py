"""Pruebas de ``utils.validaciones`` y de la jerarquía de excepciones."""

from __future__ import annotations

import math

import pytest

from utils.excepciones import (
    CalculoInvalidoError,
    DatosInsuficientesError,
    GeoLabError,
    RecursoNoDisponibleError,
    ValidacionError,
)
from utils.validaciones import (
    a_float,
    normalizar_texto,
    redondear,
    validar_filas,
    validar_longitudes,
    validar_no_negativo,
    validar_porcentaje,
    validar_positivo,
    validar_rango,
    validar_suma_porcentajes,
)


def test_jerarquia_de_excepciones() -> None:
    assert issubclass(ValidacionError, GeoLabError)
    assert issubclass(DatosInsuficientesError, ValidacionError)
    assert issubclass(CalculoInvalidoError, GeoLabError)
    assert issubclass(RecursoNoDisponibleError, GeoLabError)
    # Las excepciones de datos no deben ser también de cálculo inválido.
    assert not issubclass(ValidacionError, CalculoInvalidoError)


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        (5, 5.0),
        ("5", 5.0),
        (" 5 ", 5.0),
        ("1,5", 1.5),
        ("-2.25", -2.25),
    ],
)
def test_a_float_acepta_numeros_y_coma_decimal(entrada: object, esperado: float) -> None:
    assert a_float(entrada, "valor") == pytest.approx(esperado)


@pytest.mark.parametrize("entrada", [None, "", "   "])
def test_a_float_obligatorio_rechaza_vacios(entrada: object) -> None:
    with pytest.raises(ValidacionError, match="obligatorio"):
        a_float(entrada, "valor")


def test_a_float_permite_none_explicito() -> None:
    assert a_float(None, "valor", permitir_none=True) is None


def test_a_float_rechaza_booleano() -> None:
    with pytest.raises(ValidacionError, match="booleano"):
        a_float(True, "valor")


@pytest.mark.parametrize("texto", ["abc", "1.2.3", "NaN", "inf", "-inf"])
def test_a_float_rechaza_texto_no_numerico_o_no_finito(texto: str) -> None:
    with pytest.raises(ValidacionError):
        a_float(texto, "valor")


def test_a_float_rechaza_nan_real() -> None:
    with pytest.raises(ValidacionError, match="finito"):
        a_float(math.nan, "valor")
    with pytest.raises(ValidacionError, match="finito"):
        a_float(math.inf, "valor")


def test_validar_rango_limites_inclusivos_y_exclusivos() -> None:
    assert validar_rango(0, "x", minimo=0, maximo=10) == 0
    assert validar_rango(10, "x", minimo=0, maximo=10) == 10
    with pytest.raises(ValidacionError, match="> 0"):
        validar_rango(0, "x", minimo=0, incluir_minimo=False)
    with pytest.raises(ValidacionError, match="< 10"):
        validar_rango(10, "x", maximo=10, incluir_maximo=False)
    with pytest.raises(ValidacionError, match="≥ 0"):
        validar_rango(-0.1, "x", minimo=0)


def test_validadores_especificos() -> None:
    assert validar_positivo(1e-9, "x") > 0
    with pytest.raises(ValidacionError):
        validar_positivo(0, "x")
    assert validar_no_negativo(0, "x") == 0
    with pytest.raises(ValidacionError):
        validar_no_negativo(-1, "x")
    assert validar_porcentaje(0, "p") == 0
    assert validar_porcentaje(100, "p") == 100
    with pytest.raises(ValidacionError):
        validar_porcentaje(100.1, "p")


def test_validar_longitudes_detecta_desalineacion() -> None:
    validar_longitudes([1, 2], [3, 4], nombres=("a", "b"))
    with pytest.raises(ValidacionError, match="misma longitud"):
        validar_longitudes([1, 2], [3], nombres=("a", "b"))


def test_validar_filas_limita_entradas() -> None:
    validar_filas(500)
    with pytest.raises(ValidacionError, match="máximo"):
        validar_filas(501)


def test_validar_suma_porcentajes() -> None:
    validar_suma_porcentajes((10, 60, 30), ("grava", "arena", "finos"))
    validar_suma_porcentajes((10, 60, 29), ("grava", "arena", "finos"))  # tolerancia 1.5
    with pytest.raises(ValidacionError, match="debe ser 100"):
        validar_suma_porcentajes((10, 50, 30), ("grava", "arena", "finos"))


def test_normalizar_texto_quita_acentos_y_mayusculas() -> None:
    assert normalizar_texto("  Límite Líquido  ") == "limite liquido"
    assert normalizar_texto(None) == ""
    assert normalizar_texto("DESCARGA") == "descarga"


def test_redondear_preserva_none() -> None:
    assert redondear(None) is None
    assert redondear(1.23456, 2) == 1.23
    assert redondear(1.235, 2) == 1.24
