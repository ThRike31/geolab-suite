"""Análisis granulométrico por tamizado (ASTM D6913 / NTP 339.128).

El cálculo identifica cada tamiz por su **abertura en mm**, no por la posición
de la fila. Esto permite usar juegos de tamices distintos sin reordenar
manualmente la tabla.

Interpolación de D10, D30 y D60
--------------------------------
La curva granulométrica se interpola de forma semilogarítmica: el porcentaje
que pasa se interpola linealmente contra ``log10(abertura)`` entre los dos
tamices que encierran el porcentaje objetivo. Si el objetivo no está dentro
del rango experimental, el diámetro correspondiente se reporta como no
determinable (``None``); nunca se extrapola fuera de la curva.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from utils.excepciones import ValidacionError
from utils.validaciones import a_float, validar_filas, validar_positivo

#: Tamices de referencia (abertura en mm) usados por la interfaz.
TAMICES_ESTANDAR: tuple[tuple[str, float], ...] = (
    ('3"', 75.0),
    ('2"', 50.0),
    ('1 1/2"', 37.5),
    ('1"', 25.0),
    ('3/4"', 19.0),
    ('3/8"', 9.5),
    ("N° 4", 4.75),
    ("N° 10", 2.0),
    ("N° 20", 0.85),
    ("N° 40", 0.425),
    ("N° 60", 0.25),
    ("N° 100", 0.15),
    ("N° 200", 0.075),
)


@dataclass(frozen=True)
class PuntoTamiz:
    """Una fila procesada de la tabla granulométrica."""

    tamiz: str
    abertura_mm: float
    peso_retenido_g: float
    pct_retenido: float
    pct_retenido_acumulado: float
    pct_pasa: float


@dataclass(frozen=True)
class ResultadoGranulometria:
    """Resultado completo del ensayo granulométrico."""

    puntos: tuple[PuntoTamiz, ...]
    peso_total_g: float
    suma_retenida_g: float
    masa_pan_g: float
    grava_pct: float | None
    arena_pct: float | None
    finos_pct: float | None
    pasa_n4: float | None
    pasa_n10: float | None
    pasa_n40: float | None
    pasa_n200: float | None
    d10: float | None
    d30: float | None
    d60: float | None
    cu: float | None
    cc: float | None
    advertencias: tuple[str, ...] = field(default_factory=tuple)

    @property
    def valido(self) -> bool:
        return self.grava_pct is not None and self.arena_pct is not None


def _es_vacio(valor: object) -> bool:
    if valor is None:
        return True
    if isinstance(valor, str):
        return not valor.strip()
    try:
        return math.isnan(float(valor))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return False


def _normalizar_filas(filas: Sequence[Sequence[object]]) -> list[tuple[str, float, float]]:
    """Convierte filas heterogéneas en ``(tamiz, abertura, peso)``."""
    normalizadas: list[tuple[str, float, float]] = []
    for indice, fila in enumerate(filas, start=1):
        if isinstance(fila, dict):
            tamiz = fila.get("tamiz") or fila.get("Tamiz")
            abertura = fila.get("abertura_mm", fila.get("Abertura (mm)"))
            peso = fila.get("peso_retenido_g", fila.get("Peso Retenido (g)"))
        else:
            if len(fila) < 3:
                raise ValidacionError(
                    f"Fila {indice}: se esperaban tres columnas (tamiz, abertura, peso)."
                )
            tamiz, abertura, peso = fila[0], fila[1], fila[2]

        if _es_vacio(tamiz) and _es_vacio(abertura) and _es_vacio(peso):
            continue

        if _es_vacio(abertura):
            raise ValidacionError(f"Fila {indice}: falta la abertura del tamiz.")

        apertura_mm = validar_positivo(abertura, f"Fila {indice}: abertura (mm)")
        peso_g = 0.0 if _es_vacio(peso) else a_float(peso, f"Fila {indice}: peso retenido")
        if peso_g is None:
            peso_g = 0.0
        if peso_g < 0:
            raise ValidacionError(f"Fila {indice}: el peso retenido no puede ser negativo.")

        etiqueta = str(tamiz).strip() if not _es_vacio(tamiz) else f"{apertura_mm:g} mm"
        normalizadas.append((etiqueta, apertura_mm, peso_g))

    if not normalizadas:
        raise ValidacionError("Debe registrar al menos un tamiz con su abertura.")

    aberturas = [f[1] for f in normalizadas]
    if len(set(aberturas)) != len(aberturas):
        raise ValidacionError("Hay tamices duplicados (misma abertura en mm).")

    return normalizadas


def porcentaje_pasa_en(
    puntos: Sequence[PuntoTamiz],
    abertura_mm: float,
) -> float | None:
    """Porcentaje que pasa en una abertura dada, interpolando si es necesario.

    Devuelve ``None`` si la abertura está fuera del rango cubierto por los
    tamices medidos. No se extrapola.
    """
    if not puntos:
        return None

    ordenados = sorted(puntos, key=lambda p: p.abertura_mm)
    for punto in ordenados:
        if math.isclose(punto.abertura_mm, abertura_mm, rel_tol=1e-9):
            return punto.pct_pasa

    for inferior, superior in zip(ordenados, ordenados[1:], strict=False):
        if inferior.abertura_mm < abertura_mm < superior.abertura_mm:
            x0 = math.log10(inferior.abertura_mm)
            x1 = math.log10(superior.abertura_mm)
            y0 = inferior.pct_pasa
            y1 = superior.pct_pasa
            if math.isclose(x1, x0):
                return None
            t = (math.log10(abertura_mm) - x0) / (x1 - x0)
            return y0 + t * (y1 - y0)
    return None


def diametro_para_pasa(
    puntos: Sequence[PuntoTamiz],
    porcentaje_objetivo: float,
) -> float | None:
    """Interpola el diámetro en mm para un porcentaje que pasa dado.

    La interpolación es lineal en ``log10(abertura)``. Si el porcentaje
    objetivo queda fuera del rango medido, devuelve ``None``.
    """
    if not 0.0 <= porcentaje_objetivo <= 100.0:
        raise ValidacionError("El porcentaje objetivo debe estar entre 0 y 100.")

    ordenados = sorted(puntos, key=lambda p: p.abertura_mm)
    if len(ordenados) < 2:
        return None

    for punto in ordenados:
        if math.isclose(punto.pct_pasa, porcentaje_objetivo, abs_tol=1e-9):
            return punto.abertura_mm

    minimo = min(p.pct_pasa for p in ordenados)
    maximo = max(p.pct_pasa for p in ordenados)
    if porcentaje_objetivo < minimo or porcentaje_objetivo > maximo:
        return None

    for inferior, superior in zip(ordenados, ordenados[1:], strict=False):
        y0 = inferior.pct_pasa
        y1 = superior.pct_pasa
        if y0 <= porcentaje_objetivo <= y1 and not math.isclose(y0, y1):
            t = (porcentaje_objetivo - y0) / (y1 - y0)
            x0 = math.log10(inferior.abertura_mm)
            x1 = math.log10(superior.abertura_mm)
            return 10 ** (x0 + t * (x1 - x0))
    return None


def calcular_granulometria(
    peso_total_g: object,
    filas: Sequence[Sequence[object]],
    *,
    tolerancia_masa_pct: float = 0.5,
) -> ResultadoGranulometria:
    """Procesa una tabla granulométrica.

    Args:
        peso_total_g: masa seca total inicial (g), estrictamente positiva.
        filas: secuencia de ``(tamiz, abertura_mm, peso_retenido_g)``.
        tolerancia_masa_pct: holgura porcentual para advertir por masa no
            recuperada. La suma de retenidos nunca puede superar el total.

    Raises:
        ValidacionError: si las masas, aberturas o duplicados son inválidos.
    """
    total = validar_positivo(peso_total_g, "Peso seco total inicial")
    normalizadas = _normalizar_filas(filas)
    validar_filas(len(normalizadas))

    suma = sum(f[2] for f in normalizadas)
    if suma > total + 1e-9:
        raise ValidacionError(
            f"La suma de pesos retenidos ({suma:.2f} g) supera el peso inicial "
            f"({total:.2f} g). Revise el balance de masas."
        )

    pan = total - suma
    advertencias: list[str] = []
    if total > 0 and abs(pan) / total * 100 > tolerancia_masa_pct and pan > total * 0.5:
        advertencias.append(
            f"El material no retenido en tamices es {pan:.2f} g "
            f"({pan / total * 100:.1f} % del total); verifique si corresponde al fondo "
            "o si faltan fracciones por registrar."
        )

    ordenadas = sorted(normalizadas, key=lambda f: f[1], reverse=True)
    puntos: list[PuntoTamiz] = []
    acumulado = 0.0
    for tamiz, abertura, peso in ordenadas:
        retenido = peso / total * 100.0
        acumulado += retenido
        if acumulado > 100.0 + 1e-9:
            raise ValidacionError(
                "El porcentaje retenido acumulado supera 100 %. Revise las masas."
            )
        puntos.append(
            PuntoTamiz(
                tamiz=tamiz,
                abertura_mm=abertura,
                peso_retenido_g=peso,
                pct_retenido=retenido,
                pct_retenido_acumulado=acumulado,
                pct_pasa=100.0 - acumulado,
            )
        )

    tupla = tuple(puntos)
    pasa_n4 = porcentaje_pasa_en(tupla, 4.75)
    pasa_n10 = porcentaje_pasa_en(tupla, 2.0)
    pasa_n40 = porcentaje_pasa_en(tupla, 0.425)
    pasa_n200 = porcentaje_pasa_en(tupla, 0.075)

    grava = arena = finos = None
    if pasa_n4 is not None and pasa_n200 is not None:
        grava = 100.0 - pasa_n4
        arena = pasa_n4 - pasa_n200
        finos = pasa_n200
        if grava < -1e-9 or arena < -1e-9 or finos < -1e-9:
            raise ValidacionError("Las fracciones granulométricas resultaron negativas.")
    else:
        advertencias.append(
            "No se pudo determinar la distribución grava/arena/finos porque faltan "
            "las aberturas de referencia (4.75 mm y/o 0.075 mm)."
        )

    d10 = diametro_para_pasa(tupla, 10.0)
    d30 = diametro_para_pasa(tupla, 30.0)
    d60 = diametro_para_pasa(tupla, 60.0)
    cu = None
    cc = None
    if d10 and d60 and d10 > 0:
        cu = d60 / d10
        if d30:
            cc = (d30**2) / (d10 * d60)

    if any(v is None for v in (d10, d30, d60)):
        advertencias.append(
            "Uno o más diámetros característicos (D10, D30, D60) no pueden "
            "determinarse dentro del rango de tamices ensayados."
        )
    if (
        cu is not None
        and d60 is not None
        and d30 is not None
        and d10 is not None
        and not (d10 < d30 < d60)
    ):
        advertencias.append(
            "La secuencia D10 < D30 < D60 no se cumple; revise la consistencia "
            "de la curva granulométrica."
        )
    return ResultadoGranulometria(
        puntos=tupla,
        peso_total_g=total,
        suma_retenida_g=suma,
        masa_pan_g=pan,
        grava_pct=grava,
        arena_pct=arena,
        finos_pct=finos,
        pasa_n4=pasa_n4,
        pasa_n10=pasa_n10,
        pasa_n40=pasa_n40,
        pasa_n200=pasa_n200,
        d10=d10,
        d30=d30,
        d60=d60,
        cu=cu,
        cc=cc,
        advertencias=tuple(advertencias),
    )
