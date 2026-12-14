"""Gráficas geotécnicas reproducibles, sin dependencia de Streamlit.

Cada función devuelve los bytes PNG de la figura y cierra la figura de
Matplotlib para liberar memoria. Los mismos bytes se muestran en la interfaz y
se incorporan al informe, evitando regeneraciones innecesarias.
"""

from __future__ import annotations

import io
from collections.abc import Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from core.cbr import ResultadoMoldeCBR  # noqa: E402
from core.compresion import ResultadoCompresion  # noqa: E402
from core.consolidacion import ResultadoConsolidacion  # noqa: E402
from core.corte_directo import ResultadoCorteDirecto  # noqa: E402
from core.densidad_campo import ResultadoDensidadCampo  # noqa: E402
from core.granulometria import ResultadoGranulometria  # noqa: E402
from core.proctor import ResultadoProctor  # noqa: E402

AZUL = "#2563eb"
AZUL_OSCURO = "#0f172a"
ROJO = "#dc2626"
VIOLETA = "#7c3aed"
VERDE = "#047857"
GRIS = "#64748b"


def _configurar(ax, titulo: str, xlabel: str, ylabel: str) -> None:
    ax.set_title(titulo, fontsize=11, fontweight="bold", color=AZUL_OSCURO)
    ax.set_xlabel(xlabel, fontsize=9)
    ax.set_ylabel(ylabel, fontsize=9)
    ax.grid(True, alpha=0.25, linewidth=0.8)
    ax.tick_params(labelsize=8)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)


def _a_png(fig) -> bytes:
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return buffer.getvalue()


def grafica_granulometria(resultado: ResultadoGranulometria) -> bytes | None:
    """Curva granulométrica semilogarítmica."""
    if len(resultado.puntos) < 2:
        return None
    aberturas = np.asarray([p.abertura_mm for p in resultado.puntos], dtype=float)
    pasa = np.asarray([p.pct_pasa for p in resultado.puntos], dtype=float)
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    ax.semilogx(aberturas, pasa, "o-", color=AZUL, lw=1.8, ms=6, mec=AZUL_OSCURO, mew=0.8)
    ax.set_ylim(0, 100)
    ax.invert_xaxis()
    _configurar(
        ax,
        "Curva granulométrica",
        "Abertura del tamiz (mm, escala logarítmica)",
        "Porcentaje que pasa (%)",
    )
    for etiqueta, valor in (("D10", resultado.d10), ("D30", resultado.d30), ("D60", resultado.d60)):
        if valor is not None and valor > 0:
            ax.axvline(valor, color=GRIS, ls=":", lw=0.8)
            ax.annotate(
                f"{etiqueta}={valor:.3g} mm",
                xy=(valor, 4),
                xytext=(4, 0),
                textcoords="offset points",
                fontsize=7,
                color=GRIS,
                rotation=90,
            )
    return _a_png(fig)


def grafica_limite_liquido(
    puntos: Sequence[tuple[float, float]],
    limite_liquido: float,
    pendiente: float,
    intercepto: float,
) -> bytes | None:
    """Recta de fluidez para el límite líquido."""
    if len(puntos) < 2:
        return None
    n = np.asarray([p[0] for p in puntos], dtype=float)
    w = np.asarray([p[1] for p in puntos], dtype=float)
    x = np.log10(n)
    xf = np.linspace(x.min() - 0.05, x.max() + 0.05, 100)
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    ax.plot(x, w, "o", color=AZUL, ms=8, mec=AZUL_OSCURO, mew=0.8, label="Determinaciones")
    ax.plot(xf, pendiente * xf + intercepto, "-", color=ROJO, lw=1.6, label="Ajuste")
    ax.axvline(np.log10(25), color=GRIS, ls="--", lw=0.9)
    ax.axhline(limite_liquido, color=GRIS, ls=":", lw=0.9)
    ax.annotate(
        f"LL = {limite_liquido:.1f} %",
        xy=(np.log10(25), limite_liquido),
        xytext=(8, 8),
        textcoords="offset points",
        fontsize=8,
        color=AZUL_OSCURO,
    )
    ax.set_xticks(x)
    ax.set_xticklabels([f"{v:g}" for v in n])
    _configurar(ax, "Recta de fluidez", "Número de golpes (N)", "Humedad (%)")
    ax.legend(fontsize=8)
    return _a_png(fig)


def grafica_plasticidad(ll: float, ip: float) -> bytes:
    """Ubicación del suelo en la carta de plasticidad SUCS."""
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    x = np.linspace(0, 100, 300)
    ax.plot(x, 0.73 * (x - 20), color=AZUL_OSCURO, lw=1.2, label="Línea A")
    ax.plot(x, 0.9 * (x - 8), color=GRIS, lw=1.2, label="Línea U")
    ax.axvline(50, color=GRIS, ls=":", lw=0.9)
    ax.axhline(7, color=GRIS, ls=":", lw=0.9)
    ax.plot(ll, ip, "o", color=ROJO, ms=10, mec=AZUL_OSCURO, mew=1, zorder=5)
    ax.annotate(
        f"LL={ll:.1f}, IP={ip:.1f}",
        xy=(ll, ip),
        xytext=(8, 8),
        textcoords="offset points",
        fontsize=8,
    )
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 60)
    _configurar(ax, "Carta de plasticidad", "Límite líquido LL (%)", "Índice de plasticidad IP (%)")
    ax.legend(fontsize=8, loc="upper left")
    return _a_png(fig)


def grafica_proctor(resultado: ResultadoProctor) -> bytes:
    """Curva de compactación con ZAV y punto máximo."""
    w = np.asarray([p.humedad_pct for p in resultado.puntos], dtype=float)
    gd = np.asarray([p.densidad_seca_g_cm3 for p in resultado.puntos], dtype=float)
    a, b, c = resultado.coefs
    wf = np.linspace(max(0, w.min() - 1.5), w.max() + 1.5, 250)
    gdf = a * wf**2 + b * wf + c
    wz = np.linspace(max(0, w.min() - 1.5), w.max() + 2.5, 150)
    gs = resultado.gravedad_especifica
    gamma_w = resultado.densidad_agua_g_cm3
    gd_zav = (gs * gamma_w) / (1.0 + gs * wz / 100.0)

    fig, ax = plt.subplots(figsize=(7.2, 4.3))
    ax.plot(
        w,
        gd,
        "o",
        color=AZUL,
        ms=8,
        mec=AZUL_OSCURO,
        mew=0.8,
        label="Datos experimentales",
        zorder=5,
    )
    ax.plot(wf, gdf, "-", color=AZUL_OSCURO, lw=1.8, label="Ajuste parabólico")
    ax.plot(wz, gd_zav, "--", color=VIOLETA, lw=1.2, label="ZAV (S = 100 %)")
    ax.plot(
        resultado.omc_pct,
        resultado.mdd_g_cm3,
        "*",
        color=ROJO,
        ms=15,
        mec=AZUL_OSCURO,
        mew=0.6,
        zorder=8,
        label=f"MDD={resultado.mdd_g_cm3:.3f} g/cm³, OMC={resultado.omc_pct:.1f} %",
    )
    _configurar(ax, "Curva de compactación", "Humedad de moldeo (%)", "Densidad seca (g/cm³)")
    ax.legend(fontsize=7.5, loc="lower right")
    return _a_png(fig)


def grafica_cbr(resultados: Sequence[ResultadoMoldeCBR]) -> bytes | None:
    """Curvas carga–penetración de todos los moldes CBR."""
    if not resultados:
        return None
    fig, ax = plt.subplots(figsize=(7.2, 4.3))
    colores = [AZUL_OSCURO, AZUL, VIOLETA, VERDE, "#b45309"]
    for i, resultado in enumerate(sorted(resultados, key=lambda r: r.golpes, reverse=True)):
        p = np.asarray(resultado.penetracion_corregida_pulg, dtype=float)
        q = np.asarray(resultado.cargas_lb, dtype=float)
        color = colores[i % len(colores)]
        ax.plot(
            p,
            q,
            "o-",
            color=color,
            lw=1.4,
            ms=4,
            label=f"{resultado.golpes} golpes: CBR {resultado.cbr_diseno_pct:.1f} %",
        )
    ax.axvline(0.1, color=GRIS, ls=":", lw=0.9)
    ax.axvline(0.2, color=GRIS, ls=":", lw=0.9)
    _configurar(ax, "Curvas CBR carga–penetración", "Penetración (pulg)", "Carga (lb)")
    ax.legend(fontsize=7.5)
    return _a_png(fig)


def grafica_corte_directo(resultado: ResultadoCorteDirecto) -> bytes:
    """Envolvente de Mohr–Coulomb."""
    sigma = np.asarray([p.esfuerzo_normal_kg_cm2 for p in resultado.puntos], dtype=float)
    tau = np.asarray([p.esfuerzo_cortante_kg_cm2 for p in resultado.puntos], dtype=float)
    fig, ax = plt.subplots(figsize=(6.6, 4.2))
    ax.plot(
        sigma, tau, "o", color=AZUL, ms=8, mec=AZUL_OSCURO, mew=0.8, label="Especímenes", zorder=5
    )
    sf = np.linspace(0, max(sigma.max() * 1.25, 0.1), 100)
    ax.plot(
        sf,
        resultado.cohesion_kg_cm2 + sf * resultado.tan_phi,
        "-",
        color=ROJO,
        lw=1.8,
        label=f"τ = {resultado.cohesion_kg_cm2:.3f} + σ·tan({resultado.phi_grados:.1f}°)",
    )
    ax.set_xlim(left=0)
    ax.set_ylim(bottom=0)
    _configurar(
        ax,
        "Envolvente de Mohr–Coulomb",
        "Esfuerzo normal σ (kg/cm²)",
        "Esfuerzo cortante τ (kg/cm²)",
    )
    ax.legend(fontsize=8)
    return _a_png(fig)


def grafica_compresion(resultado: ResultadoCompresion) -> bytes:
    """Curva esfuerzo–deformación unitaria."""
    eps = np.asarray([p.deformacion_unitaria_pct for p in resultado.puntos], dtype=float)
    sigma = np.asarray([p.esfuerzo_kg_cm2 for p in resultado.puntos], dtype=float)
    fig, ax = plt.subplots(figsize=(6.8, 4.2))
    ax.plot(eps, sigma, "o-", color=AZUL_OSCURO, lw=1.6, ms=4, mec=AZUL, label="Curva")
    ax.plot(
        resultado.deformacion_falla_pct,
        resultado.qu_kg_cm2,
        "*",
        color=ROJO,
        ms=14,
        zorder=6,
        label=f"qu = {resultado.qu_kg_cm2:.3f} kg/cm²",
    )
    ax.set_xlim(left=0)
    ax.set_ylim(bottom=0)
    _configurar(ax, "Compresión no confinada", "Deformación unitaria ε (%)", "Esfuerzo σ (kg/cm²)")
    ax.legend(fontsize=8)
    return _a_png(fig)


def grafica_consolidacion(resultado: ResultadoConsolidacion) -> bytes:
    """Curva e–log σ' de carga y descarga."""
    fig, ax = plt.subplots(figsize=(6.8, 4.2))
    for fase, color, marcador in (("Carga", AZUL_OSCURO, "o"), ("Descarga", VIOLETA, "s")):
        pts = [p for p in resultado.puntos if p.fase == fase]
        if not pts:
            continue
        p = np.asarray([x.presion_kg_cm2 for x in pts], dtype=float)
        e = np.asarray([x.relacion_vacios for x in pts], dtype=float)
        ax.semilogx(p, e, marker=marcador, ls="-", color=color, lw=1.5, ms=5, label=fase)
    ax.invert_yaxis()
    _configurar(
        ax,
        "Consolidación unidimensional",
        "Presión σ' (kg/cm², escala log)",
        "Relación de vacíos e",
    )
    ax.legend(fontsize=8)
    return _a_png(fig)


def grafica_densidad_campo(resultado: ResultadoDensidadCampo) -> bytes:
    """Comparación entre MDD de laboratorio y densidad seca de campo."""
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    if resultado.mdd_g_cm3 is None:
        ax.bar(
            ["Densidad seca\n de campo"], [resultado.densidad_seca_g_cm3], color=AZUL, width=0.45
        )
        ax.text(
            0,
            resultado.densidad_seca_g_cm3,
            f"{resultado.densidad_seca_g_cm3:.3f}",
            ha="center",
            va="bottom",
            fontsize=9,
        )
    else:
        barras = ax.bar(
            ["MDD laboratorio", "Densidad seca\n de campo"],
            [resultado.mdd_g_cm3, resultado.densidad_seca_g_cm3],
            color=[AZUL_OSCURO, VERDE if resultado.cumple_95 else ROJO],
            width=0.45,
        )
        ax.axhline(resultado.mdd_g_cm3 * 0.95, color=ROJO, ls="--", lw=1, label="95 % MDD")
        for barra, valor in zip(
            barras, [resultado.mdd_g_cm3, resultado.densidad_seca_g_cm3], strict=True
        ):
            ax.text(
                barra.get_x() + barra.get_width() / 2,
                valor,
                f"{valor:.3f}",
                ha="center",
                va="bottom",
                fontsize=9,
            )
        ax.legend(fontsize=8)
    _configurar(ax, "Densidad de campo", "", "Densidad seca (g/cm³)")
    return _a_png(fig)
