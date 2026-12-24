"""Pruebas del análisis granulométrico (ASTM D6913).

La curva de prueba se construyó para que los porcentajes que pasan sean
múltiplos exactos de 10 en cada tamiz de referencia, de modo que D10, D30 y D60
se puedan verificar sin repetir el algoritmo de interpolación.
"""

from __future__ import annotations

import math

import pytest

from core.granulometria import (
    calcular_granulometria,
    diametro_para_pasa,
    porcentaje_pasa_en,
)
from utils.excepciones import ValidacionError

# Masa total 1000 g; retenidos suman 900 g y el pan aporta 100 g.
RETENIDOS = [
    ('3/4"', 19.0, 0.0),  # pasa acumulado 100 %
    ('3/8"', 9.5, 100.0),  # pasa 90 %
    ("N° 4", 4.75, 100.0),  # pasa 80 %
    ("N° 10", 2.0, 100.0),  # pasa 70 %
    ("N° 20", 0.85, 100.0),  # pasa 60 %
    ("N° 40", 0.425, 100.0),  # pasa 50 %
    ("N° 60", 0.25, 100.0),  # pasa 40 %
    ("N° 100", 0.15, 100.0),  # pasa 30 %
    ("N° 200", 0.075, 200.0),  # pasa 10 %
]


@pytest.fixture()
def resultado():
    return calcular_granulometria(1000.0, RETENIDOS)


def test_porcentajes_retenidos_y_pasantes(resultado) -> None:
    por_tamiz = {p.abertura_mm: p for p in resultado.puntos}
    assert por_tamiz[19.0].pct_retenido == pytest.approx(0.0)
    assert por_tamiz[4.75].pct_retenido == pytest.approx(10.0)
    assert por_tamiz[4.75].pct_retenido_acumulado == pytest.approx(20.0)
    assert por_tamiz[4.75].pct_pasa == pytest.approx(80.0)
    assert por_tamiz[0.075].pct_retenido_acumulado == pytest.approx(90.0)
    assert por_tamiz[0.075].pct_pasa == pytest.approx(10.0)
    assert resultado.suma_retenida_g == pytest.approx(900.0)
    assert resultado.masa_pan_g == pytest.approx(100.0)


def test_fracciones_grava_arena_finos(resultado) -> None:
    assert resultado.grava_pct == pytest.approx(20.0)
    assert resultado.arena_pct == pytest.approx(70.0)
    assert resultado.finos_pct == pytest.approx(10.0)
    assert resultado.grava_pct + resultado.arena_pct + resultado.finos_pct == pytest.approx(100.0)
    assert resultado.valido is True


def test_tamices_de_referencia(resultado) -> None:
    assert resultado.pasa_n4 == pytest.approx(80.0)
    assert resultado.pasa_n10 == pytest.approx(70.0)
    assert resultado.pasa_n40 == pytest.approx(50.0)
    assert resultado.pasa_n200 == pytest.approx(10.0)


def test_diametros_caracteristicos_y_coeficientes(resultado) -> None:
    assert resultado.d10 == pytest.approx(0.075)
    assert resultado.d30 == pytest.approx(0.15)
    assert resultado.d60 == pytest.approx(0.85)
    # Cu y Cc calculados a mano:
    assert resultado.cu == pytest.approx(0.85 / 0.075)
    assert resultado.cc == pytest.approx(0.15**2 / (0.075 * 0.85))


def test_interpolacion_semilogaritmica_en_punto_medio_geometrico(resultado) -> None:
    abertura = math.sqrt(0.85 * 0.425)
    # En el punto medio geométrico sobre log(abertura), el porcentaje es el promedio.
    assert porcentaje_pasa_en(resultado.puntos, abertura) == pytest.approx(55.0)
    assert diametro_para_pasa(resultado.puntos, 55.0) == pytest.approx(abertura)


def test_porcentaje_en_tamiz_exacto(resultado) -> None:
    assert porcentaje_pasa_en(resultado.puntos, 2.0) == pytest.approx(70.0)


def test_no_se_extrapola_fuera_del_rango(resultado) -> None:
    assert porcentaje_pasa_en(resultado.puntos, 0.001) is None
    assert porcentaje_pasa_en(resultado.puntos, 100.0) is None
    assert diametro_para_pasa(resultado.puntos, 5.0) is None  # mínimo pasa = 10 %
    assert diametro_para_pasa(resultado.puntos, 100.0) == pytest.approx(19.0)


def test_objetivo_de_diametro_invalido() -> None:
    with pytest.raises(ValidacionError, match="entre 0 y 100"):
        diametro_para_pasa((), 101)


def test_filas_tipo_diccionario() -> None:
    filas = [
        {"tamiz": "N° 4", "abertura_mm": 4.75, "peso_retenido_g": 200.0},
        {"tamiz": "N° 200", "abertura_mm": 0.075, "peso_retenido_g": 300.0},
    ]
    r = calcular_granulometria(1000.0, filas)
    assert len(r.puntos) == 2


def test_filas_completamente_vacias_se_omiten() -> None:
    filas = [*RETENIDOS, (None, None, None)]
    r = calcular_granulometria(1000.0, filas)
    assert len(r.puntos) == len(RETENIDOS)


def test_suma_de_retenidos_mayor_que_total() -> None:
    with pytest.raises(ValidacionError, match="supera el peso inicial"):
        calcular_granulometria(100.0, [("A", 4.75, 80.0), ("B", 2.0, 40.0)])


def test_aberturas_duplicadas() -> None:
    with pytest.raises(ValidacionError, match="duplicados"):
        calcular_granulometria(1000.0, [("A", 4.75, 10.0), ("B", 4.75, 10.0)])


def test_peso_retenido_negativo() -> None:
    with pytest.raises(ValidacionError, match="negativo"):
        calcular_granulometria(1000.0, [("A", 4.75, -1.0)])


def test_falta_abertura_en_fila_no_vacia() -> None:
    with pytest.raises(ValidacionError, match="abertura"):
        calcular_granulometria(1000.0, [("A", None, 10.0)])


def test_peso_total_no_positivo() -> None:
    with pytest.raises(ValidacionError):
        calcular_granulometria(0.0, RETENIDOS)


def test_sin_filas_validas() -> None:
    with pytest.raises(ValidacionError, match="al menos un tamiz"):
        calcular_granulometria(1000.0, [(None, None, None)])


def test_falta_tamiz_de_referencia_genera_advertencia() -> None:
    r = calcular_granulometria(1000.0, [("9.5", 9.5, 100.0), ("2.0", 2.0, 100.0)])
    assert r.grava_pct is None
    assert r.arena_pct is None
    assert r.finos_pct is None
    assert any("grava/arena/finos" in a for a in r.advertencias)


def test_valor_no_numerico() -> None:
    with pytest.raises(ValidacionError, match="no es un número"):
        calcular_granulometria(1000.0, [("A", "x", 10.0)])


def test_fondo_medido_cierra_balance_y_tamiz_interpolado_conserva_origen() -> None:
    r = calcular_granulometria(
        1000, [("N° 4", 4.75, 150), ("N° 200", 0.075, 600)], masa_fondo_g=250
    )
    assert r.balance_cerrado
    assert r.finos_pct == pytest.approx(25)
    assert r.origen_pasante(0.075) == "Tamiz registrado"
    assert r.origen_pasante(0.425) == "Interpolado"
    assert r.origen_pasante(0.040) == "No determinable"


@pytest.mark.parametrize(("fondo", "diferencia"), [(200, 50), (255, -5), (249.9, 0.1)])
def test_balance_abierto_distingue_fondo_de_perdida_o_exceso(fondo, diferencia) -> None:
    r = calcular_granulometria(
        1000, [("N° 4", 4.75, 150), ("N° 200", 0.075, 600)], masa_fondo_g=fondo
    )
    assert r.fondo_medido
    assert not r.balance_cerrado
    assert r.diferencia_masa_g == pytest.approx(diferencia)
    assert r.pasa_n200 == pytest.approx(fondo / 10)
    assert any("Balance abierto" in aviso for aviso in r.advertencias)


def test_fondo_no_pesado_y_retenido_en_blanco_no_son_cero() -> None:
    provisional = calcular_granulometria(100, [("N° 200", 0.075, 100)])
    verificado = calcular_granulometria(100, [("N° 200", 0.075, 100)], masa_fondo_g=0)
    assert not provisional.balance_cerrado
    assert verificado.balance_cerrado
    with pytest.raises(ValidacionError, match="falta la masa retenida"):
        calcular_granulometria(100, [("N° 200", 0.075, None)], masa_fondo_g=0)
