"""Clasificación de suelos SUCS (ASTM D2487) y AASHTO (M 145 / D3282).

Criterios implementados
-----------------------
SUCS:
    * Suelos finos: ≥ 50 % pasa el tamiz N° 200.
    * Suelos gruesos: < 50 % pasa N° 200; se subdividen en grava (G) o arena
      (S) según la fracción gruesa dominante.
    * Frontera de finos: < 5 % (solo gradación), > 12 % (solo finos) y
      5–12 % (símbolo dual).
    * La línea A es ``IP = 0.73 (LL - 20)`` y la línea U es
      ``IP = 0.9 (LL - 8)``.

AASHTO:
    * Grupos A-1 a A-7 y sus subdivisiones, con índice de grupo (IG) según
      M 145. Para A-1-a, A-1-b, A-2-4, A-2-5 y A-3, IG = 0.

Cuando faltan datos indispensables, el resultado se marca como
**indeterminado**. No se asume una clasificación por conveniencia.
"""

from __future__ import annotations

from dataclasses import dataclass

from utils.excepciones import ValidacionError
from utils.validaciones import (
    validar_porcentaje,
    validar_suma_porcentajes,
)


@dataclass(frozen=True)
class ResultadoSUCS:
    """Resultado de la clasificación SUCS."""

    simbolo: str
    descripcion: str
    determinado: bool
    grupo: str | None = None
    motivo: str | None = None

    @property
    def etiqueta(self) -> str:
        return self.simbolo if self.determinado else "Indeterminada"


@dataclass(frozen=True)
class ResultadoAASHTO:
    """Resultado de la clasificación AASHTO."""

    simbolo: str
    descripcion: str
    indice_grupo: int | None
    determinado: bool
    motivo: str | None = None

    @property
    def etiqueta(self) -> str:
        if not self.determinado:
            return "Indeterminada"
        return f"{self.simbolo} ({self.indice_grupo})"


_DESC_SUCS: dict[str, str] = {
    "GW": "Grava bien graduada",
    "GP": "Grava mal graduada",
    "GM": "Grava limosa",
    "GC": "Grava arcillosa",
    "SW": "Arena bien graduada",
    "SP": "Arena mal graduada",
    "SM": "Arena limosa",
    "SC": "Arena arcillosa",
    "ML": "Limo inorgánico de baja plasticidad",
    "CL": "Arcilla inorgánica de baja plasticidad",
    "CL-ML": "Arcilla limosa de baja plasticidad",
    "MH": "Limo inorgánico de alta plasticidad",
    "CH": "Arcilla inorgánica de alta plasticidad",
}

_DESC_AASHTO: dict[str, str] = {
    "A-1-a": "Fragmentos de roca, grava y arena bien graduadas",
    "A-1-b": "Grava y arena gruesa",
    "A-2-4": "Grava y arena limosa",
    "A-2-5": "Grava y arena limosa (LL > 40)",
    "A-2-6": "Grava y arena arcillosa",
    "A-2-7": "Grava y arena arcillosa (LL > 40)",
    "A-3": "Arena fina",
    "A-4": "Suelo limoso",
    "A-5": "Suelo limoso elástico",
    "A-6": "Suelo arcilloso",
    "A-7-5": "Suelo arcilloso (IP ≤ LL - 30)",
    "A-7-6": "Suelo arcilloso (IP > LL - 30)",
}


def _simbolo_fino(ll: float | None, ip: float | None, es_np: bool) -> str | None:
    """Devuelve el símbolo SUCS de la fracción fina, o ``None`` si falta dato."""
    if es_np:
        return "ML"
    if ll is None or ip is None:
        return None
    linea_a = 0.73 * (ll - 20.0)
    if ll < 50.0:
        if ip < 4.0:
            return "ML"
        if 4.0 <= ip <= 7.0 and ip >= linea_a:
            return "CL-ML"
        if ip > 7.0 and ip >= linea_a:
            return "CL"
        return "ML"
    return "CH" if ip >= linea_a else "MH"


def clasificar_sucs(
    grava_pct: object,
    arena_pct: object,
    finos_pct: object,
    ll: float | None = None,
    ip: float | None = None,
    *,
    cu: float | None = None,
    cc: float | None = None,
    es_np: bool = False,
    es_organico: bool = False,
) -> ResultadoSUCS:
    """Clasifica un suelo según SUCS (ASTM D2487).

    Args:
        grava_pct, arena_pct, finos_pct: porcentajes de la muestra total.
        ll, ip: límite líquido e índice de plasticidad. Pueden ser ``None``
            si no se determinaron.
        cu, cc: coeficientes de uniformidad y curvatura.
        es_np: la fracción fina es no plástica.
        es_organico: la muestra contiene materia orgánica. La clasificación
            OL/OH/Pt no se infiere solo con LL/IP; se marca indeterminada
            cuando la fracción fina es relevante.

    Returns:
        ResultadoSUCS con ``determinado=False`` si faltan datos.
    """
    validar_suma_porcentajes(
        (grava_pct, arena_pct, finos_pct),
        ("% grava", "% arena", "% finos"),
    )
    g = validar_porcentaje(grava_pct, "% grava")
    a = validar_porcentaje(arena_pct, "% arena")
    f = validar_porcentaje(finos_pct, "% finos")

    if es_organico and f >= 5.0:
        motivo = (
            "La clasificación de suelos orgánicos (OL, OH, Pt) requiere el contenido "
            "de materia orgánica y criterios adicionales; no se determina automáticamente."
        )
        return ResultadoSUCS("Indeterminada", motivo, False, motivo=motivo)

    if f >= 50.0:
        simbolo = _simbolo_fino(ll, ip, es_np)
        if simbolo is None:
            motivo = (
                "Suelo fino: se requieren el límite líquido y el índice de plasticidad "
                "para ubicar la muestra en la carta de plasticidad."
            )
            return ResultadoSUCS("Indeterminada", motivo, False, grupo="fino", motivo=motivo)
        return ResultadoSUCS(
            simbolo,
            _DESC_SUCS[simbolo],
            True,
            grupo="fino",
        )

    prefijo = "G" if g > a else "S"
    base = "Grava" if prefijo == "G" else "Arena"
    cu_min = 4.0 if prefijo == "G" else 6.0

    bien_graduada: bool | None = None
    if cu is not None and cc is not None:
        bien_graduada = cu >= cu_min and 1.0 <= cc <= 3.0

    fino = _simbolo_fino(ll, ip, es_np)

    if f < 5.0:
        if bien_graduada is None:
            motivo = (
                f"{base}: con menos de 5 % de finos se requieren Cu y Cc para decidir "
                "entre bien y mal graduada."
            )
            return ResultadoSUCS("Indeterminada", motivo, False, grupo=prefijo, motivo=motivo)
        sufijo = "W" if bien_graduada else "P"
        simbolo = f"{prefijo}{sufijo}"
        return ResultadoSUCS(simbolo, _DESC_SUCS[simbolo], True, grupo=prefijo)

    if f > 12.0:
        if fino is None:
            motivo = (
                f"{base} con más de 12 % de finos: se requieren LL e IP para determinar "
                "si los finos son limosos o arcillosos."
            )
            return ResultadoSUCS("Indeterminada", motivo, False, grupo=prefijo, motivo=motivo)
        if fino == "CL-ML":
            simbolo = f"{prefijo}C-{prefijo}M"
            descripcion = f"{base} con finos limo-arcillosos (CL-ML)"
        elif fino in {"CL", "CH"}:
            simbolo = f"{prefijo}C"
            descripcion = f"{base} arcillosa"
        else:
            simbolo = f"{prefijo}M"
            descripcion = f"{base} limosa"
        return ResultadoSUCS(simbolo, descripcion, True, grupo=prefijo)

    # 5 % ≤ finos ≤ 12 %: símbolo dual.
    if bien_graduada is None or fino is None:
        motivo = (
            f"{base} con 5–12 % de finos: se requieren Cu, Cc, LL e IP para emitir el símbolo dual."
        )
        return ResultadoSUCS("Indeterminada", motivo, False, grupo=prefijo, motivo=motivo)

    sufijo_gradacion = "W" if bien_graduada else "P"
    if fino == "CL-ML":
        simbolo = f"{prefijo}{sufijo_gradacion}-{prefijo}C-{prefijo}M"
        descripcion = f"{base} con finos limo-arcillosos y clasificación dual"
    elif fino in {"CL", "CH"}:
        simbolo = f"{prefijo}{sufijo_gradacion}-{prefijo}C"
        descripcion = f"{base} arcillosa con clasificación dual"
    else:
        simbolo = f"{prefijo}{sufijo_gradacion}-{prefijo}M"
        descripcion = f"{base} limosa con clasificación dual"
    return ResultadoSUCS(simbolo, descripcion, True, grupo=prefijo)


def _indice_grupo(
    simbolo: str,
    p200: float,
    ll: float | None,
    ip: float | None,
) -> int:
    """Calcula el índice de grupo (IG) de AASHTO M 145."""
    if simbolo in {"A-1-a", "A-1-b", "A-2-4", "A-2-5", "A-3"}:
        return 0
    if ip is None:
        return 0
    if simbolo in {"A-2-6", "A-2-7"}:
        gi = 0.01 * max(0.0, p200 - 15.0) * max(0.0, ip - 10.0)
    else:
        ll_val = ll if ll is not None else 0.0
        gi = max(0.0, p200 - 35.0) * (0.2 + 0.005 * max(0.0, ll_val - 40.0))
        gi += 0.01 * max(0.0, p200 - 15.0) * max(0.0, ip - 10.0)
    return int(round(max(0.0, gi)))


def clasificar_aashto(
    p200: object,
    p40: object,
    p10: object,
    ll: float | None = None,
    ip: float | None = None,
    *,
    es_np: bool = False,
) -> ResultadoAASHTO:
    """Clasifica un suelo según AASHTO M 145.

    ``p200``, ``p40`` y ``p10`` son los porcentajes que pasan los tamices
    N° 200, N° 40 y N° 10, respectivamente.
    """
    f200 = validar_porcentaje(p200, "% pasa N° 200")
    f40 = validar_porcentaje(p40, "% pasa N° 40")
    f10 = validar_porcentaje(p10, "% pasa N° 10")

    if f10 + 1e-9 < f40 or f40 + 1e-9 < f200:
        raise ValidacionError("Los porcentajes que pasan deben cumplir %N°10 ≥ %N°40 ≥ %N°200.")

    pi = 0.0 if es_np else ip
    if es_np:
        pi = 0.0

    def indeterminado(motivo: str) -> ResultadoAASHTO:
        return ResultadoAASHTO("Indeterminada", motivo, None, False, motivo=motivo)

    if f200 <= 35.0:
        if pi is not None and f200 <= 15.0 and f40 <= 30.0 and f10 <= 50.0 and pi <= 6.0:
            simbolo = "A-1-a"
        elif pi is not None and f200 <= 25.0 and f40 <= 50.0 and pi <= 6.0:
            simbolo = "A-1-b"
        elif f200 <= 10.0 and f40 >= 51.0 and (es_np or pi == 0.0):
            simbolo = "A-3"
        else:
            if ll is None or pi is None:
                return indeterminado(
                    "Grupo A-2: se requieren LL e IP para determinar la subdivisión."
                )
            if ll <= 40.0 and pi <= 10.0:
                simbolo = "A-2-4"
            elif ll > 40.0 and pi <= 10.0:
                simbolo = "A-2-5"
            elif ll <= 40.0 and pi > 10.0:
                simbolo = "A-2-6"
            else:
                simbolo = "A-2-7"
    else:
        if ll is None or pi is None:
            return indeterminado("Grupos A-4 a A-7: se requieren LL e IP para clasificar el suelo.")
        if ll <= 40.0 and pi <= 10.0:
            simbolo = "A-4"
        elif ll > 40.0 and pi <= 10.0:
            simbolo = "A-5"
        elif ll <= 40.0 and pi > 10.0:
            simbolo = "A-6"
        elif pi <= ll - 30.0:
            simbolo = "A-7-5"
        else:
            simbolo = "A-7-6"

    gi = _indice_grupo(simbolo, f200, ll, pi)
    return ResultadoAASHTO(simbolo, _DESC_AASHTO[simbolo], gi, True)
