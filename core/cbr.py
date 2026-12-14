"""Ensayo CBR (ASTM D1883 / NTP 339.145).

Cálculo
-------
El CBR se define como la carga necesaria para penetrar un pistón normalizado,
expresada como porcentaje de la carga patrón:

    CBR(0.1") = P(0.1") / 3000 lb × 100
    CBR(0.2") = P(0.2") / 4500 lb × 100

La corrección de origen de ASTM D1883 se aplica cuando la parte inicial de la
curva es cóncava hacia arriba: se traza la tangente de máxima pendiente y se
desplaza el origen hasta su intersección con el eje de penetración. La carga se
interpola dentro del intervalo medido; **nunca se extrapola**.

Valor de diseño
---------------
Si el CBR a 0.2" es mayor que el de 0.1", se adopta el de 0.2" (ASTM D1883).
No se denomina ``CBR al 95 % de la MDD`` salvo que exista una interpolación
explícita de CBR contra densidad seca, y en ese caso se marca como estimación.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from utils.excepciones import CalculoInvalidoError, DatosInsuficientesError, ValidacionError
from utils.validaciones import validar_longitudes, validar_positivo

CARGA_PATRON_01_LB = 3000.0
CARGA_PATRON_02_LB = 4500.0


@dataclass(frozen=True)
class ResultadoMoldeCBR:
    """Resultado CBR de un molde compactado con cierta energía."""

    golpes: int
    cbr_01_pct: float
    cbr_02_pct: float
    cbr_diseno_pct: float
    carga_01_lb: float
    carga_02_lb: float
    origen_corregido: bool
    desplazamiento_origen_pulg: float
    penetracion_corregida_pulg: tuple[float, ...]
    cargas_lb: tuple[float, ...]
    densidad_seca_g_cm3: float | None = None
    advertencias: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class EstimacionCBR95MDD:
    """Estimación CBR al 95 % de la MDD por interpolación densidad–CBR."""

    cbr_pct: float | None
    densidad_objetivo_g_cm3: float
    determinada: bool
    etiqueta: str = "Estimación por interpolación; no reemplaza el ensayo CBR de diseño."
    motivo: str | None = None


def _normalizar_curva(
    penetracion_pulg: object,
    carga_lb: object,
) -> tuple[np.ndarray, np.ndarray]:
    p = np.asarray(penetracion_pulg, dtype=float).ravel()
    q = np.asarray(carga_lb, dtype=float).ravel()
    validar_longitudes(p, q, nombres=("penetraciones", "cargas"))
    if len(p) < 3:
        raise DatosInsuficientesError("La curva CBR requiere al menos tres puntos.")
    if len(p) > 500:
        raise ValidacionError("Demasiados puntos en la curva CBR (máximo 500).")
    if not np.isfinite(p).all() or not np.isfinite(q).all():
        raise ValidacionError("Las penetraciones y cargas deben ser números finitos.")
    if (p < 0).any():
        raise ValidacionError("La penetración no puede ser negativa.")
    if (q < 0).any():
        raise ValidacionError("La carga no puede ser negativa.")
    if np.any(np.diff(p) <= 0):
        raise ValidacionError("Las penetraciones deben ser estrictamente crecientes.")
    if not (p.min() <= 0.1 <= p.max()) or not (p.min() <= 0.2 <= p.max()):
        raise DatosInsuficientesError(
            'La curva debe cubrir las penetraciones de 0.1" y 0.2" para calcular el CBR.'
        )
    if q[-1] <= 0 or q.max() <= 0:
        raise CalculoInvalidoError("La curva de carga es nula o no tiene carga positiva.")
    return p, q


def _correccion_origen(p: np.ndarray, q: np.ndarray) -> tuple[np.ndarray, float, bool]:
    """Aplica la corrección de origen si la rama inicial es cóncava hacia arriba.

    Devuelve ``(penetraciones_corregidas, desplazamiento, aplicada)``. Se usa la
    secante de mayor pendiente en la zona inicial (hasta 0.1"). La tangente se
    prolonga hasta cortar el eje horizontal; el corte positivo se resta a todas
    las penetraciones.
    """
    candidatos = [(i, i + 1) for i in range(len(p) - 1) if p[i + 1] <= 0.1 + 1e-12]
    if not candidatos:
        return p, 0.0, False
    pendientes = []
    for i, j in candidatos:
        dp = p[j] - p[i]
        if dp > 0:
            pendientes.append(((q[j] - q[i]) / dp, i, j))
    if not pendientes:
        return p, 0.0, False
    pendiente, i, _ = max(pendientes, key=lambda item: item[0])
    if pendiente <= 0:
        return p, 0.0, False
    x0 = float(p[i] - q[i] / pendiente)
    if x0 <= 1e-6 or x0 >= p[-1]:
        return p, 0.0, False
    corregidas = p - x0
    if corregidas.min() < -1e-9:
        corregidas = np.maximum(corregidas, 0.0)
    if not (
        corregidas.min() <= 0.1 <= corregidas.max() and corregidas.min() <= 0.2 <= corregidas.max()
    ):
        return p, 0.0, False
    return corregidas, x0, True


def calcular_molde_cbr(
    penetracion_pulg: object,
    carga_lb: object,
    *,
    golpes: int,
    densidad_seca_g_cm3: float | None = None,
    aplicar_correccion_origen: bool = True,
) -> ResultadoMoldeCBR:
    """Calcula el CBR de un molde a 0.1" y 0.2"."""
    p, q = _normalizar_curva(penetracion_pulg, carga_lb)
    if golpes <= 0:
        raise ValidacionError("El número de golpes debe ser positivo.")

    advertencias: list[str] = []
    p_corr = p
    x0 = 0.0
    aplicada = False
    if aplicar_correccion_origen:
        p_corr, x0, aplicada = _correccion_origen(p, q)
        if aplicada:
            advertencias.append(
                f"Se aplicó corrección de origen: desplazamiento = {x0:.3f} pulg. "
                "El CBR se calculó con la penetración corregida."
            )

    carga_01 = float(np.interp(0.1, p_corr, q))
    carga_02 = float(np.interp(0.2, p_corr, q))
    if carga_01 <= 0 or carga_02 <= 0:
        raise CalculoInvalidoError('La carga interpolada a 0.1" o 0.2" es nula; revise la curva.')

    cbr_01 = carga_01 / CARGA_PATRON_01_LB * 100.0
    cbr_02 = carga_02 / CARGA_PATRON_02_LB * 100.0
    cbr_diseno = cbr_02 if cbr_02 > cbr_01 else cbr_01

    if cbr_diseno > 100.0:
        advertencias.append(
            f"El CBR de diseño ({cbr_diseno:.1f} %) supera 100 %; verifique la "
            "calibración de la prensa y la carga patrón."
        )
    if max(cbr_01, cbr_02) > 0 and min(cbr_01, cbr_02) / max(cbr_01, cbr_02) < 0.5:
        advertencias.append(
            'Existe una diferencia notable entre el CBR a 0.1" y 0.2"; '
            "revise la curva y la corrección de origen."
        )

    return ResultadoMoldeCBR(
        golpes=int(golpes),
        cbr_01_pct=cbr_01,
        cbr_02_pct=cbr_02,
        cbr_diseno_pct=cbr_diseno,
        carga_01_lb=carga_01,
        carga_02_lb=carga_02,
        origen_corregido=aplicada,
        desplazamiento_origen_pulg=x0,
        penetracion_corregida_pulg=tuple(float(v) for v in p_corr),
        cargas_lb=tuple(float(v) for v in q),
        densidad_seca_g_cm3=densidad_seca_g_cm3,
        advertencias=tuple(advertencias),
    )


def calcular_cbr(
    moldes: dict[int, tuple[object, object]],
    *,
    densidades_secas_g_cm3: dict[int, float] | None = None,
    aplicar_correccion_origen: bool = True,
) -> tuple[ResultadoMoldeCBR, ...]:
    """Calcula todos los moldes CBR.

    ``moldes`` asocia número de golpes con ``(penetraciones, cargas)``.
    """
    if not moldes:
        raise DatosInsuficientesError("Debe registrar al menos un molde CBR.")
    if len(moldes) > 10:
        raise ValidacionError("Demasiados moldes CBR (máximo 10).")
    densidades = densidades_secas_g_cm3 or {}
    resultados: list[ResultadoMoldeCBR] = []
    for golpes in sorted(moldes, reverse=True):
        try:
            p, q = moldes[golpes]
            densidad = densidades.get(golpes)
            if densidad is not None:
                densidad = validar_positivo(densidad, f"{golpes} golpes: densidad seca")
            resultados.append(
                calcular_molde_cbr(
                    p,
                    q,
                    golpes=golpes,
                    densidad_seca_g_cm3=densidad,
                    aplicar_correccion_origen=aplicar_correccion_origen,
                )
            )
        except (ValidacionError, CalculoInvalidoError) as exc:
            raise ValidacionError(f"Molde de {golpes} golpes: {exc}") from exc
    return tuple(resultados)


def estimar_cbr_95_mdd(
    resultados: tuple[ResultadoMoldeCBR, ...],
    mdd_g_cm3: object,
    *,
    factor: float = 0.95,
) -> EstimacionCBR95MDD:
    """Interpola CBR contra densidad seca en ``0.95·MDD``.

    Es una **estimación** que exige al menos dos moldes con densidad seca y que
    el objetivo quede dentro del intervalo ensayado. No se extrapola.
    """
    mdd = validar_positivo(mdd_g_cm3, "MDD")
    if not 0.0 < factor <= 1.0:
        raise ValidacionError("El factor de compactación debe estar entre 0 y 1.")
    objetivo = mdd * factor
    pares = [
        (r.densidad_seca_g_cm3, r.cbr_diseno_pct)
        for r in resultados
        if r.densidad_seca_g_cm3 is not None
    ]
    if len(pares) < 2:
        return EstimacionCBR95MDD(
            cbr_pct=None,
            densidad_objetivo_g_cm3=objetivo,
            determinada=False,
            motivo="Se requieren al menos dos moldes con densidad seca registrada.",
        )
    pares.sort(key=lambda par: par[0])
    densidades = np.asarray([di for di, _ in pares], dtype=float)
    cb = np.asarray([c for _, c in pares], dtype=float)
    if objetivo < densidades.min() - 1e-9 or objetivo > densidades.max() + 1e-9:
        return EstimacionCBR95MDD(
            cbr_pct=None,
            densidad_objetivo_g_cm3=objetivo,
            determinada=False,
            motivo=(
                f"El 95 % de la MDD ({objetivo:.3f} g/cm³) queda fuera del intervalo "
                f"ensayado [{densidades.min():.3f}, {densidades.max():.3f}] g/cm³. "
                "No se extrapola."
            ),
        )
    return EstimacionCBR95MDD(
        cbr_pct=float(np.interp(objetivo, densidades, cb)),
        densidad_objetivo_g_cm3=objetivo,
        determinada=True,
    )
