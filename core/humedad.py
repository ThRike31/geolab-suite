"""Contenido de humedad natural (ASTM D2216 / NTP 339.127).

La humedad gravimétrica se define como:

    w (%) = (M_húmedo - M_seco) / (M_seco - M_recipiente) × 100

donde todas las masas están en gramos. El denominador es la masa de sólidos
secos y debe ser estrictamente positiva.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import mean, pstdev

from utils.excepciones import ValidacionError
from utils.validaciones import validar_filas, validar_no_negativo, validar_positivo


@dataclass(frozen=True)
class ResultadoEspecimenHumedad:
    """Resultado de un espécimen individual."""

    identificacion: str
    masa_agua_g: float
    masa_solidos_g: float
    humedad_pct: float


@dataclass(frozen=True)
class ResultadoHumedad:
    """Resumen del ensayo de contenido de humedad."""

    especimenes: tuple[ResultadoEspecimenHumedad, ...]
    promedio_pct: float
    desviacion_pct: float
    n_especimenes: int
    advertencias: tuple[str, ...] = field(default_factory=tuple)

    @property
    def valido(self) -> bool:
        return self.n_especimenes > 0


def calcular_especimen(
    identificacion: str,
    masa_recipiente_g: object,
    masa_recipiente_mas_humedo_g: object,
    masa_recipiente_mas_seco_g: object,
) -> ResultadoEspecimenHumedad:
    """Calcula la humedad de un espécimen.

    Validaciones:
        * Todas las masas deben ser finitas y positivas.
        * ``M_recipiente + húmedo ≥ M_recipiente + seco`` (el agua no puede ser negativa).
        * ``M_recipiente + seco > M_recipiente`` (masa de sólidos positiva).
    """
    mc = validar_no_negativo(masa_recipiente_g, "Masa del recipiente")
    mh = validar_positivo(masa_recipiente_mas_humedo_g, "Masa recipiente + suelo húmedo")
    ms = validar_positivo(masa_recipiente_mas_seco_g, "Masa recipiente + suelo seco")

    if mh < ms:
        raise ValidacionError(
            f"{identificacion}: la masa húmeda ({mh:.2f} g) no puede ser menor "
            f"que la masa seca ({ms:.2f} g)."
        )
    if ms <= mc:
        raise ValidacionError(
            f"{identificacion}: la masa seca ({ms:.2f} g) debe ser mayor que "
            f"la masa del recipiente ({mc:.2f} g)."
        )

    masa_agua = mh - ms
    masa_solidos = ms - mc
    humedad = (masa_agua / masa_solidos) * 100.0

    return ResultadoEspecimenHumedad(
        identificacion=identificacion.strip() or "M",
        masa_agua_g=masa_agua,
        masa_solidos_g=masa_solidos,
        humedad_pct=humedad,
    )


def calcular_humedad(
    especimenes: list[dict[str, object]],
) -> ResultadoHumedad:
    """Calcula el resumen de humedad para una lista de especímenes.

    Cada elemento debe contener las claves ``id``, ``mc``, ``mcms`` y ``mcds``.
    """
    validar_filas(len(especimenes))
    if not especimenes:
        raise ValidacionError("Debe registrar al menos un espécimen.")

    resultados: list[ResultadoEspecimenHumedad] = []
    for i, datos in enumerate(especimenes, start=1):
        try:
            identificacion = str(datos.get("id") or f"Espécimen {i}")
            resultados.append(
                calcular_especimen(
                    identificacion,
                    datos.get("mc"),
                    datos.get("mcms"),
                    datos.get("mcds"),
                )
            )
        except ValidacionError as exc:
            raise ValidacionError(f"Espécimen {i}: {exc}") from exc

    humedades = [r.humedad_pct for r in resultados]
    promedio = mean(humedades)
    desviacion = pstdev(humedades) if len(humedades) > 1 else 0.0

    advertencias: list[str] = []
    if len(humedades) > 1 and max(humedades) > 0:
        rango_relativo = (max(humedades) - min(humedades)) / max(humedades) * 100
        if rango_relativo > 20:
            advertencias.append(
                "Control interno de dispersión: el rango relativo supera el 20 % del máximo. Verifique la homogeneidad "
                "de la muestra y el manejo de las cápsulas."
            )

    return ResultadoHumedad(
        especimenes=tuple(resultados),
        promedio_pct=promedio,
        desviacion_pct=desviacion,
        n_especimenes=len(resultados),
        advertencias=tuple(advertencias),
    )
