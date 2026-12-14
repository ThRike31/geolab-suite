"""Consolidación unidimensional (ASTM D2435 / NTP 339.154).

Relación de vacíos
------------------
Con la deformación axial acumulada ``Δh`` y la altura inicial ``H0``:

    e = e0 - (Δh / H0) · (1 + e0)

Índices de compresibilidad
--------------------------
Para la rama de carga (presión creciente, relación de vacíos decreciente):

    Cc = -Δe / Δlog10(σ')

Para la rama de descarga (presión decreciente, relación de vacíos creciente):

    Cs = -Δe / Δlog10(σ')

Si no existen al menos dos puntos de descarga válidos, ``Cs`` se reporta como
**no determinable**. No se estima como ``Cc/5`` ni con otro valor supuesto.

La rama de carga se valida como monótona. El ``Cc`` se obtiene de la parte final
de la rama de carga (últimos dos puntos), que corresponde a la pendiente
virgen; si se requiere otro intervalo, debe dividirse el ensayo en tramos.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import numpy as np

from utils.excepciones import CalculoInvalidoError, DatosInsuficientesError, ValidacionError
from utils.validaciones import (
    normalizar_texto,
    validar_longitudes,
    validar_positivo,
)


@dataclass(frozen=True)
class PuntoConsolidacion:
    """Punto de la curva e–log σ'."""

    presion_kg_cm2: float
    deformacion_mm: float
    relacion_vacios: float
    fase: str


@dataclass(frozen=True)
class ResultadoConsolidacion:
    """Resultado del ensayo de consolidación."""

    puntos: tuple[PuntoConsolidacion, ...]
    cc: float
    cs: float | None
    e0: float
    compresibilidad: str
    advertencias: tuple[str, ...] = field(default_factory=tuple)
    motivo_cs: str | None = None


def _fase(valor: object, indice: int) -> Literal["carga", "descarga"]:
    texto = normalizar_texto(valor)
    if texto in {"carga", "cargando", "load", "loading", "c"}:
        return "carga"
    if texto in {"descarga", "descargando", "unload", "unloading", "d"}:
        return "descarga"
    raise ValidacionError(
        f"Fila {indice}: la fase debe ser 'Carga' o 'Descarga' (se recibió '{valor}')."
    )


def _compresibilidad(cc: float) -> str:
    if cc < 0.20:
        return "Baja compresibilidad"
    if cc < 0.40:
        return "Media compresibilidad"
    return "Alta compresibilidad"


def calcular_consolidacion(
    altura_inicial_mm: object,
    relacion_vacios_inicial: object,
    presiones_kg_cm2: object,
    deformaciones_mm: object,
    fases: object,
) -> ResultadoConsolidacion:
    """Procesa una curva edométrica de carga y descarga."""
    h0 = validar_positivo(altura_inicial_mm, "Altura inicial del espécimen")
    e0 = validar_positivo(relacion_vacios_inicial, "Relación de vacíos inicial")
    if not 0.1 <= e0 <= 5.0:
        raise ValidacionError("La relación de vacíos inicial e0 debe estar entre 0.1 y 5.0.")

    presiones = np.asarray(presiones_kg_cm2, dtype=float).ravel()
    deformaciones = np.asarray(deformaciones_mm, dtype=float).ravel()
    fases_arr = np.asarray(fases, dtype=object).ravel()
    validar_longitudes(
        presiones,
        deformaciones,
        fases_arr,
        nombres=("presiones", "deformaciones", "fases"),
    )
    if len(presiones) < 2:
        raise DatosInsuficientesError("La consolidación requiere al menos dos puntos.")
    if len(presiones) > 500:
        raise ValidacionError("Demasiados puntos de consolidación (máximo 500).")
    if not np.isfinite(presiones).all() or not np.isfinite(deformaciones).all():
        raise ValidacionError("Presiones y deformaciones deben ser números finitos.")
    if np.any(presiones <= 0):
        raise ValidacionError(
            "Todas las presiones deben ser positivas para usar escala logarítmica."
        )
    if np.any(deformaciones < 0):
        raise ValidacionError("La deformación acumulada no puede ser negativa.")

    fases_norm = [_fase(valor, i) for i, valor in enumerate(fases_arr, start=1)]
    if "carga" not in fases_norm:
        raise DatosInsuficientesError("No hay puntos de carga; no se puede calcular Cc.")

    relacion = e0 - (deformaciones / h0) * (1.0 + e0)
    if np.any(relacion <= 0):
        raise CalculoInvalidoError(
            "La relación de vacíos calculada es ≤ 0; revise H0, e0 o las deformaciones."
        )

    idx_carga = [i for i, fase in enumerate(fases_norm) if fase == "carga"]
    idx_descarga = [i for i, fase in enumerate(fases_norm) if fase == "descarga"]
    if idx_carga != list(range(idx_carga[0], idx_carga[-1] + 1)):
        raise ValidacionError(
            "Los puntos de carga deben ser un bloque continuo al inicio del ensayo."
        )

    p_carga = presiones[idx_carga]
    e_carga = relacion[idx_carga]
    if len(p_carga) < 2:
        raise DatosInsuficientesError("Se requieren al menos dos puntos de carga para calcular Cc.")
    if np.any(np.diff(p_carga) <= 0):
        raise ValidacionError("Las presiones de carga deben ser estrictamente crecientes.")
    if np.any(np.diff(e_carga) >= 1e-9):
        raise CalculoInvalidoError(
            "En la rama de carga la relación de vacíos debe disminuir al aumentar la presión."
        )

    # Pendiente virgen: últimos dos puntos de carga.
    p1, p2 = float(p_carga[-2]), float(p_carga[-1])
    e1, e2 = float(e_carga[-2]), float(e_carga[-1])
    d_log = np.log10(p2) - np.log10(p1)
    if d_log <= 0:
        raise CalculoInvalidoError("No se puede calcular Cc: presiones de carga no crecientes.")
    cc = -(e2 - e1) / d_log
    if not np.isfinite(cc) or cc <= 0:
        raise CalculoInvalidoError("El Cc calculado no es positivo; revise la rama de carga.")

    advertencias: list[str] = []
    cs: float | None = None
    motivo_cs: str | None = None
    if len(idx_descarga) < 2:
        motivo_cs = (
            "No se registraron al menos dos puntos de descarga válidos; "
            "Cs no es determinable y no se estima."
        )
        advertencias.append(motivo_cs)
    else:
        p_desc = presiones[idx_descarga]
        e_desc = relacion[idx_descarga]
        if np.any(np.diff(p_desc) >= 0):
            raise ValidacionError("Las presiones de descarga deben ser estrictamente decrecientes.")
        if np.any(np.diff(e_desc) <= -1e-9):
            raise CalculoInvalidoError(
                "En la rama de descarga la relación de vacíos debe aumentar al disminuir la presión."
            )
        pendiente = float(np.polyfit(np.log10(p_desc), e_desc, 1)[0])
        cs = -pendiente
        if not np.isfinite(cs) or cs < 0:
            raise CalculoInvalidoError("El Cs calculado no es válido.")
        if cs > cc * 1.5:
            advertencias.append(
                f"Cs ({cs:.4f}) es mayor que Cc ({cc:.4f}); revise la rama de descarga "
                "y el intervalo de presiones."
            )

    if len(idx_carga) == 2:
        advertencias.append(
            "Solo hay dos puntos de carga; el Cc se calcula con una única secante. "
            "Se recomienda registrar más escalones."
        )

    puntos = tuple(
        PuntoConsolidacion(
            presion_kg_cm2=float(presiones[i]),
            deformacion_mm=float(deformaciones[i]),
            relacion_vacios=float(relacion[i]),
            fase=fases_norm[i].capitalize(),
        )
        for i in range(len(presiones))
    )

    return ResultadoConsolidacion(
        puntos=puntos,
        cc=cc,
        cs=cs,
        e0=e0,
        compresibilidad=_compresibilidad(cc),
        advertencias=tuple(advertencias),
        motivo_cs=motivo_cs,
    )
