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
import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from utils.excepciones import ValidacionError
from utils.validaciones import validar_filas, validar_no_negativo, validar_positivo

# Margen para la aritmética en punto flotante, en gramos.
_MARGEN_NUMERICO_G = 1e-9
SERIE_FORMATO_LABORATORIO = "Formato de laboratorio"
# Aberturas nominales y registros históricos de los cortes de interés.
_CORTES_EXPERIMENTALES = (
    (4, (4.75, 4.78)),
    (10, (2.0,)),
    (40, (0.425, 0.426)),
    (200, (0.075, 0.074)),
)
_DESIGNACION_NUMERADA = re.compile(r"(?:n[.°º\s]*|no[.\s]*|#\s*)(4|10|40|200)", re.IGNORECASE)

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
    ("N° 140", 0.106),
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
    fondo_medido: bool = False
    diferencia_masa_g: float | None = None
    masa_seca_post_lavado_g: float | None = None
    masa_finos_lavado_g: float | None = None
    diferencia_lavado_g: float | None = None
    abertura_n200_mm: float = 0.075
    serie_tamices: str | None = None

    @property
    def lavado_previo(self) -> bool:
        return self.masa_seca_post_lavado_g is not None

    @property
    def origen_finos_lavado(self) -> str:
        return (
            "Por diferencia de pesadas"
            if self.diferencia_lavado_g is None
            else "Pesada independiente"
        )

    @property
    def valido(self) -> bool:
        return self.grava_pct is not None and self.arena_pct is not None

    @property
    def balance_cerrado(self) -> bool:
        return self.diferencia_masa_g == 0.0 and self.diferencia_lavado_g in (None, 0.0)

    @property
    def pasantes_referencia(self) -> tuple[tuple[int, float, float | None], ...]:
        return (
            (4, 4.75, self.pasa_n4),
            (10, 2.0, self.pasa_n10),
            (40, 0.425, self.pasa_n40),
            (200, self.abertura_n200_mm, self.pasa_n200),
        )

    def corte_n200_para_clasificacion(self) -> tuple[float | None, str, tuple[float, float] | None]:
        """Aplica la base de clasificación de la serie sin alterar el ensayo."""
        if self.serie_tamices != SERIE_FORMATO_LABORATORIO:
            return self.corte_nominal_n200()

        punto = self.tamices_experimentales[200]
        if punto is None or punto.abertura_mm not in (0.074, 0.075):
            return None, "Registre un N° 200 identificable a 0.074 o 0.075 mm", None
        return (
            punto.pct_pasa,
            f"Formato de laboratorio · {punto.abertura_mm:.3f} mm · "
            f"{self.origen_pasante(punto.abertura_mm)} · Criterio de compatibilidad",
            None,
        )

    def corte_nominal_n200(self) -> tuple[float | None, str, tuple[float, float] | None]:
        """Pasante nominal, procedencia y cotas si el corte está entre tamices."""
        nominal = 0.075
        pasante = porcentaje_pasa_en(self.puntos, nominal)
        if pasante is None:
            return None, "Falta una lectura o dos tamices que acoten 0.075 mm", None
        for punto in self.puntos:
            if math.isclose(punto.abertura_mm, nominal, rel_tol=1e-9):
                return pasante, f"Corte nominal 0.075 mm · {self.origen_pasante(nominal)}", None
        superior = min(
            (p for p in self.puntos if p.abertura_mm > nominal), key=lambda p: p.abertura_mm
        )
        inferior = max(
            (p for p in self.puntos if p.abertura_mm < nominal), key=lambda p: p.abertura_mm
        )
        cotas = inferior.pct_pasa, superior.pct_pasa
        origen = (
            f"Estimado a 0.075 mm por interpolación semilogarítmica entre "
            f"{inferior.abertura_mm:g} y {superior.abertura_mm:g} mm. "
            f"Cotas del pasante: {cotas[0]:.4f}–{cotas[1]:.4f} %"
        )
        return pasante, origen, cotas

    @property
    def tamices_experimentales(self) -> dict[int, PuntoTamiz | None]:
        """Identifica los cortes por su designación o por una abertura única registrada."""
        por_numero: dict[int, list[PuntoTamiz]] = {}
        for punto in self.puntos:
            if designacion := _DESIGNACION_NUMERADA.fullmatch(punto.tamiz):
                por_numero.setdefault(int(designacion[1]), []).append(punto)
        cortes = {}
        for numero, aberturas in _CORTES_EXPERIMENTALES:
            candidatos = por_numero.get(numero) or [
                punto for punto in self.puntos if punto.abertura_mm in aberturas
            ]
            if numero == 200 and self.lavado_previo:
                # El corte del lavado ya fue identificado y validado por el motor.
                candidatos = [p for p in self.puntos if p.abertura_mm == self.abertura_n200_mm]
            cortes[numero] = candidatos[0] if len(candidatos) == 1 else None
        return cortes

    @property
    def fracciones_experimentales(self) -> tuple[float | None, float | None, float | None]:
        """Grava, arena y finos en los cortes registrados, sin interpolar pasantes."""
        cortes = self.tamices_experimentales
        n4, n200 = cortes[4], cortes[200]
        grava = n4.pct_retenido_acumulado if n4 else None
        finos = n200.pct_pasa if n200 else None
        arena = (
            n4.pct_pasa - n200.pct_pasa
            if n4 and n200 and n4.abertura_mm > n200.abertura_mm
            else None
        )
        return grava, arena, finos

    def origen_pasante(self, abertura_mm: float) -> str:
        if any(math.isclose(p.abertura_mm, abertura_mm, rel_tol=1e-9) for p in self.puntos):
            if self.lavado_previo:
                if abertura_mm == self.abertura_n200_mm:
                    return (
                        "Lavado + fondo medido" if self.fondo_medido else "Lavado + fondo estimado"
                    )
                return "Tamiz registrado + lavado"
            return "Tamiz registrado"
        if porcentaje_pasa_en(self.puntos, abertura_mm) is not None:
            return "Interpolado (curva con lavado)" if self.lavado_previo else "Interpolado"
        return "No determinable"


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
        if _es_vacio(peso):
            raise ValidacionError(
                f"Fila {indice}: falta la masa retenida. Ingrese 0 si fue medida como cero."
            )
        peso_g = validar_no_negativo(peso, f"Fila {indice}: peso retenido (no negativo)")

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

    coincidencias = [p.abertura_mm for p in ordenados if p.pct_pasa == porcentaje_objetivo]
    if coincidencias:
        # El tramo horizontal determina un intervalo de diámetros.
        return coincidencias[0] if len(coincidencias) == 1 else None

    minimo = min(p.pct_pasa for p in ordenados)
    maximo = max(p.pct_pasa for p in ordenados)
    if porcentaje_objetivo < minimo or porcentaje_objetivo > maximo:
        return None

    for inferior, superior in zip(ordenados, ordenados[1:], strict=False):
        y0 = inferior.pct_pasa
        y1 = superior.pct_pasa
        if y0 < porcentaje_objetivo < y1:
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
    masa_fondo_g: object = None,
    masa_seca_post_lavado_g: object = None,
    masa_finos_lavado_medida_g: object = None,
) -> ResultadoGranulometria:
    """Procesa una tabla granulométrica.

    Args:
        peso_total_g: masa seca total inicial (g), estrictamente positiva.
        filas: secuencia de ``(tamiz, abertura_mm, peso_retenido_g)``.
        tolerancia_masa_pct: umbral interno histórico de advertencia adicional.
        masa_fondo_g: pesada independiente del fondo. Al faltar, el cálculo
            es provisional y el remanente se muestra como estimación.
        masa_seca_post_lavado_g: pesada seca de todo el material recuperado
            antes del tamizado seco. Su ausencia selecciona tamizado seco.
        masa_finos_lavado_medida_g: pesada independiente opcional del sólido
            que pasó el tamiz del lavado. Permite comprobar el balance del lavado.

    Raises:
        ValidacionError: si las masas, aberturas o duplicados son inválidos.
    """
    total = validar_positivo(peso_total_g, "Peso seco total inicial")
    normalizadas = _normalizar_filas(filas)
    validar_filas(len(normalizadas))

    advertencias: list[str] = []
    ordenadas = sorted(normalizadas, key=lambda f: f[1], reverse=True)
    aberturas = {abertura for _, abertura, _ in ordenadas}
    abertura_n200 = 0.074 if 0.074 in aberturas and 0.075 not in aberturas else 0.075
    base_tamizado = total
    posterior = finos_lavado = diferencia_lavado = None
    if masa_seca_post_lavado_g is not None:
        posterior = validar_positivo(masa_seca_post_lavado_g, "Masa seca posterior al lavado")
        if posterior - total > _MARGEN_NUMERICO_G:
            raise ValidacionError("La masa seca posterior al lavado supera la masa seca inicial.")
        base_tamizado = posterior
        candidatos_n200 = [abertura for _, abertura, _ in ordenadas if abertura in (0.074, 0.075)]
        if len(candidatos_n200) != 1 or candidatos_n200[0] != ordenadas[-1][1]:
            raise ValidacionError(
                "En lavado previo registre un único N° 200 (0.075 o 0.074 mm) "
                "como último tamiz y use la misma abertura de lavado."
            )
        abertura_n200 = candidatos_n200[0]
        if masa_finos_lavado_medida_g is None:
            finos_lavado = max(0.0, total - posterior)
            advertencias.append(
                "Finos del lavado calculados por diferencia de pesadas. Esta diferencia "
                "no permite detectar pérdidas accidentales durante el lavado."
            )
        else:
            finos_lavado = validar_no_negativo(
                masa_finos_lavado_medida_g, "Masa medida de finos del lavado"
            )
            if finos_lavado > total:
                raise ValidacionError(
                    "La masa medida de finos del lavado supera la masa seca inicial."
                )
            diferencia_lavado = total - math.fsum((posterior, finos_lavado))
            if abs(diferencia_lavado) <= _MARGEN_NUMERICO_G:
                diferencia_lavado = 0.0
            else:
                tipo = "pérdida" if diferencia_lavado > 0 else "exceso"
                advertencias.append(
                    f"Balance abierto en lavado: {tipo} de {abs(diferencia_lavado):.4g} g."
                )
    elif masa_finos_lavado_medida_g is not None:
        raise ValidacionError(
            "Para registrar finos del lavado indique la masa seca posterior al lavado."
        )
    if abertura_n200 == 0.074:
        advertencias.append(
            "N° 200 registrado a 0.074 mm. El pasante experimental no se transfiere "
            "como pasante de 0.075 mm."
        )

    pesos = [fila[2] for fila in ordenadas]
    suma = math.fsum(pesos)
    if suma - base_tamizado > _MARGEN_NUMERICO_G:
        referencia = (
            "la masa seca posterior al lavado" if posterior is not None else "el peso inicial"
        )
        raise ValidacionError(
            f"La suma de pesos retenidos ({suma:.2f} g) supera {referencia} "
            f"({base_tamizado:.2f} g). Revise el balance de masas."
        )

    masa_lavado = finos_lavado if finos_lavado is not None else 0.0
    fondo_medido = masa_fondo_g is not None
    pan = (
        validar_no_negativo(masa_fondo_g, "Masa medida del fondo")
        if fondo_medido
        else max(0.0, base_tamizado - suma)
    )
    recuperada_tamizado = math.fsum((suma, pan)) if fondo_medido else base_tamizado
    diferencia = base_tamizado - recuperada_tamizado if fondo_medido else None
    if diferencia is None:
        advertencias.append(
            "Falta la pesada del fondo. El remanente por diferencia no distingue fondo y pérdida. "
            "Los pasantes son provisionales."
        )
    elif abs(diferencia) <= _MARGEN_NUMERICO_G:
        diferencia = 0.0
        recuperada_tamizado = base_tamizado
    else:
        desbalance_pct = 100 * abs(diferencia) / base_tamizado
        tipo = "pérdida" if diferencia > 0 else "exceso"
        advertencias.append(
            f"Balance abierto: {tipo} en tamizado de {abs(diferencia):.4g} g ({desbalance_pct:.4g} %). "
            "Revise las pesadas antes de usar el resultado en clasificación."
        )
        if desbalance_pct > tolerancia_masa_pct:
            advertencias.append(
                f"El desbalance supera el umbral interno de aviso ({tolerancia_masa_pct:g} %)."
            )

    recuperada = math.fsum((recuperada_tamizado, masa_lavado))
    if diferencia in (None, 0.0) and diferencia_lavado in (None, 0.0):
        recuperada = total
    porcentaje_recuperado = 100.0 * (recuperada / total)

    puntos: list[PuntoTamiz] = []
    for indice, (tamiz, abertura, peso) in enumerate(ordenadas):
        retenido = peso / total * 100.0
        acumulado = min(total, math.fsum(pesos[: indice + 1])) / total * 100.0
        # Sumar la fracción pasante evita perder precisión al restar
        # porcentajes acumulados, especialmente cerca de 5 y 12 %.
        masa_pasante = math.fsum((masa_lavado, pan, *pesos[indice + 1 :]))
        pct_pasa = min(recuperada, masa_pasante) / total * 100.0
        puntos.append(
            PuntoTamiz(
                tamiz=tamiz,
                abertura_mm=abertura,
                peso_retenido_g=peso,
                pct_retenido=retenido,
                pct_retenido_acumulado=acumulado,
                pct_pasa=pct_pasa,
            )
        )

    tupla = tuple(puntos)
    pasa_n4 = porcentaje_pasa_en(tupla, 4.75)
    pasa_n10 = porcentaje_pasa_en(tupla, 2.0)
    pasa_n40 = porcentaje_pasa_en(tupla, 0.425)
    pasa_n200 = porcentaje_pasa_en(tupla, abertura_n200)

    grava = arena = finos = None
    if pasa_n4 is not None and pasa_n200 is not None:
        grava = porcentaje_recuperado - pasa_n4
        arena = pasa_n4 - pasa_n200
        finos = pasa_n200
        if grava < -1e-9 or arena < -1e-9 or finos < -1e-9:
            raise ValidacionError("Las fracciones granulométricas resultaron negativas.")
    else:
        advertencias.append(
            "No se pudo determinar la distribución grava/arena/finos porque faltan "
            f"las aberturas de referencia (4.75 mm y/o {abertura_n200:g} mm)."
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
            "determinarse de forma única en el rango de tamices ensayados."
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
        fondo_medido=fondo_medido,
        diferencia_masa_g=diferencia,
        masa_seca_post_lavado_g=posterior,
        masa_finos_lavado_g=finos_lavado,
        diferencia_lavado_g=diferencia_lavado,
        abertura_n200_mm=abertura_n200,
    )
