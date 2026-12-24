"""Gráficas geotécnicas reproducibles, sin dependencia de Streamlit.

Cada función devuelve los bytes PNG de la figura y cierra la figura de
Matplotlib inmediatamente para no acumular memoria entre ejecuciones.
"""

from __future__ import annotations

import io
from collections.abc import Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.ticker import (  # noqa: E402
    FuncFormatter,
    LogLocator,
    MaxNLocator,
    MultipleLocator,
    NullFormatter,
)

from core.compresion import ResultadoCompresion  # noqa: E402
from core.consolidacion import ResultadoConsolidacion  # noqa: E402
from core.densidad_campo import ResultadoDensidadCampo  # noqa: E402
from core.granulometria import ResultadoGranulometria  # noqa: E402
from core.proctor import ResultadoProctor  # noqa: E402
from utils.formato import decimal_visible  # noqa: E402

plt.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Segoe UI", "Arial", "Tahoma", "sans-serif"],
        "font.size": 9,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.labelsize": 9,
        "axes.grid": True,
        "grid.alpha": 0.22,
        "grid.linewidth": 0.6,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.facecolor": "white",
        "axes.facecolor": "#fbfdff",
        "legend.framealpha": 0.92,
        "legend.edgecolor": "#d8e1ea",
        "savefig.facecolor": "white",
        "axes.unicode_minus": False,
    }
)


AZUL = "#1f77b4"
AZUL_OSCURO = "#0f3460"
NARANJA = "#e67e22"
VERDE = "#27ae60"
ROJO = "#c0392b"
VIOLETA = "#7c3aed"
GRIS = "#64748b"


def _a_png(fig) -> bytes:
    try:
        fig.tight_layout()
    except (ValueError, RuntimeError):
        # Algunas figuras con leyenda externa pueden no ajustar perfecto; bbox_inches evita recorte.
        fig.subplots_adjust(left=0.10, right=0.96, top=0.90, bottom=0.14)
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return buffer.getvalue()


def _configurar(ax, titulo: str, xlabel: str, ylabel: str) -> None:
    ax.set_title(titulo, fontsize=10, fontweight="bold", color="#1e293b", pad=8)
    ax.set_xlabel(xlabel, fontsize=9)
    ax.set_ylabel(ylabel, fontsize=9)
    ax.tick_params(labelsize=8)
    ax.grid(True, alpha=0.28, linewidth=0.6)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)


def _limpiar_ticks_log_x(ax) -> None:
    """Evita que las etiquetas de ticks menores del eje log se superpongan.

    Deja solo las décadas (10^n) como marcas etiquetadas, con fuente pequeña, y
    oculta las etiquetas de submúltiplos (2x10^n, 3x10^n, ...).
    """
    ax.xaxis.set_major_locator(LogLocator(base=10))
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.tick_params(axis="x", which="major", labelsize=7.5)
    ax.tick_params(axis="x", which="minor", labelsize=0)


def grafica_granulometria(resultado: ResultadoGranulometria) -> bytes | None:
    """Curva de los tamices medidos con las fracciones experimentales."""
    puntos = [(p.abertura_mm, p.pct_pasa) for p in resultado.puntos if p.pct_pasa is not None]
    if len(puntos) < 2:
        return None
    aberturas = np.array([p[0] for p in puntos], dtype=float)
    pasa = np.array([p[1] for p in puntos], dtype=float)

    fig, (ax, pie) = plt.subplots(2, 1, figsize=(8.3, 5.0), gridspec_kw={"height_ratios": (9, 1)})
    ax.semilogx(aberturas, pasa, "-", color=AZUL, lw=1.8, zorder=3)
    dentro_de_escala = (pasa >= 0) & (pasa <= 100)
    ax.plot(
        aberturas[dentro_de_escala],
        pasa[dentro_de_escala],
        "o",
        color=AZUL,
        ms=5,
        markerfacecolor="white",
        clip_on=False,
        zorder=4,
    )
    _configurar(
        ax,
        "Curva granulométrica · Lavado previo"
        if resultado.lavado_previo
        else "Curva granulométrica",
        "Abertura del tamiz (mm, escala logarítmica)",
        "Porcentaje acumulado que pasa (%)",
    )
    # No expandir la escala vertical por valores fuera del intervalo en un ensayo provisional.
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_locator(MultipleLocator(10))
    ax.yaxis.set_minor_locator(MultipleLocator(5))
    ax.xaxis.set_minor_locator(LogLocator(base=10, subs=np.arange(2, 10)))
    ax.grid(which="major", alpha=0.46, linewidth=0.65)
    ax.grid(which="minor", alpha=0.2, linewidth=0.45)
    ax.margins(x=0.06)
    ax.invert_xaxis()

    etiquetas: list[str] = []
    for etiqueta, valor in (("D10", resultado.d10), ("D30", resultado.d30), ("D60", resultado.d60)):
        if valor is not None and valor > 0:
            ax.axvline(valor, color=GRIS, ls=":", lw=0.8, alpha=0.9)
            etiquetas.append(f"{etiqueta} = {decimal_visible(valor, 2)} mm")
    if etiquetas:
        ax.text(
            0.02,
            0.03,
            "\n".join(etiquetas),
            transform=ax.transAxes,
            fontsize=7.5,
            va="bottom",
            ha="left",
            color="#334155",
            linespacing=1.5,
            bbox={"boxstyle": "round,pad=0.35", "fc": "white", "ec": "#cbd5e1", "alpha": 0.95},
        )
    _limpiar_ticks_log_x(ax)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda valor, _: f"{valor:g}"))
    pie.axis("off")
    cuadro = pie.table(
        cellText=[
            [
                decimal_visible(valor, 2) if valor is not None else "No determinable"
                for valor in resultado.fracciones_experimentales
            ]
        ],
        colLabels=["GRAVA (%)", "ARENA (%)", "FINOS (%)"],
        cellLoc="center",
        bbox=(0, 0.05, 1, 0.9),
    )
    cuadro.auto_set_font_size(False)
    cuadro.set_fontsize(9)
    for (fila, _), celda in cuadro.get_celld().items():
        celda.set_edgecolor("#aabaca")
        celda.set_linewidth(0.65)
        if fila == 0:
            celda.set_facecolor("#e7eef6")
            celda.set_text_props(weight="bold", color=AZUL_OSCURO)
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
    golpes = np.array([p[0] for p in puntos], dtype=float)
    humedades = np.array([p[1] for p in puntos], dtype=float)
    x = np.geomspace(golpes.min(), golpes.max(), 120)
    y = pendiente * np.log10(x) + intercepto

    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    ax.semilogx(golpes, humedades, "o", color=AZUL, ms=7, label="Puntos medidos")
    ax.semilogx(x, y, "-", color=AZUL_OSCURO, lw=1.5, label="Ajuste lineal")
    ax.semilogx(
        [25],
        [limite_liquido],
        "s",
        color=NARANJA,
        ms=8,
        label=f"LL = {limite_liquido:.2f} % a 25 golpes",
    )
    ax.axvline(25, color=GRIS, ls="--", lw=0.8, alpha=0.6)
    ax.axhline(limite_liquido, color=GRIS, ls="--", lw=0.8, alpha=0.4)
    _configurar(
        ax,
        "Curva de fluidez - Límite líquido",
        "Número de golpes, N (escala log)",
        "Contenido de humedad w (%)",
    )
    ax.legend(fontsize=8, loc="best", framealpha=0.95)
    minimo, maximo = ax.get_xlim()
    separacion = np.log(maximo / minimo) * 0.07
    marcas = [
        n
        for n in MaxNLocator(nbins=6, integer=True).tick_values(golpes.min(), golpes.max())
        if minimo < n < maximo and abs(np.log(n / 25)) > separacion
    ]
    ax.set_xticks(sorted([25, *marcas]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda n, _: f"{n:g}"))
    ax.xaxis.set_minor_formatter(NullFormatter())
    return _a_png(fig)


def grafica_carta_plasticidad(limite_liquido: float, indice_plasticidad: float) -> bytes:
    """Ubicación del suelo en la carta de plasticidad SUCS."""
    fig, ax = plt.subplots(figsize=(6.8, 4.2))
    x = np.linspace(0, max(100, limite_liquido + 15), 300)
    ax.plot(x, 0.73 * (x - 20), color=AZUL_OSCURO, lw=1.2, label="Línea A")
    ax.plot(x, 0.9 * (x - 8), color=GRIS, lw=1.2, label="Línea U")
    ax.axvline(50, color=GRIS, ls="--", lw=0.8)
    ax.axhline(4, color=GRIS, ls="--", lw=0.8)
    ax.plot(
        limite_liquido,
        indice_plasticidad,
        "o",
        color=ROJO,
        ms=9,
        label=f"Muestra · LL {limite_liquido:g} %, IP {indice_plasticidad:g} %",
    )
    ax.set_xlim(0, max(100, limite_liquido + 15))
    ax.set_ylim(0, max(60, indice_plasticidad + 10))
    _configurar(
        ax,
        "Carta de plasticidad de Casagrande",
        "Límite líquido LL (%)",
        "Índice de plasticidad IP (%)",
    )
    ax.legend(fontsize=7.5, loc="best")
    return _a_png(fig)


def grafica_proctor(resultado: ResultadoProctor) -> bytes:
    """Curva de compactación con ZAV y punto máximo."""
    puntos = [(p.humedad_pct, p.densidad_seca_g_cm3) for p in resultado.puntos]
    humedades = np.array([p[0] for p in puntos], dtype=float)
    densidades = np.array([p[1] for p in puntos], dtype=float)

    fig, ax = plt.subplots(figsize=(7.8, 4.8))
    ax.plot(humedades, densidades, "o", color=AZUL, ms=7, label="Puntos medidos")

    w_min, w_max = humedades.min() - 1.0, humedades.max() + 3.0
    wf = np.linspace(max(1.0, w_min), w_max, 200)

    coefs = getattr(resultado, "coefs", None)
    if coefs is None:
        coefs = getattr(resultado, "coeficientes", None)
    curva_valida = bool(getattr(resultado, "valido", getattr(resultado, "curva_valida", False)))
    if coefs is not None and curva_valida and not np.isnan(coefs[0]):
        a, b, c = coefs
        gdf = a * wf**2 + b * wf + c
        ax.plot(wf, gdf, "-", color=AZUL_OSCURO, lw=1.8, label="Ajuste parabólico")
    else:
        orden = np.argsort(humedades)
        ax.plot(
            humedades[orden], densidades[orden], "--", color=AZUL_OSCURO, lw=1.2, label="Tendencia"
        )

    if resultado.omc_pct > 0 and resultado.mdd_g_cm3 > 0:
        ax.plot(
            [resultado.omc_pct],
            [resultado.mdd_g_cm3],
            "*",
            color=NARANJA,
            ms=13,
            label=f"MDD={resultado.mdd_g_cm3:.3f} g/cm³\nOMC={resultado.omc_pct:.1f} %",
        )

    gz = resultado.gravedad_especifica / (1 + (wf / 100) * resultado.gravedad_especifica)
    mascara = gz >= densidades.min() - 0.08
    if mascara.any():
        ax.plot(
            wf[mascara],
            gz[mascara],
            "--",
            color=GRIS,
            lw=1.0,
            label=f"Saturación 100%\n(Gs={resultado.gravedad_especifica:.2f})",
        )

    _configurar(
        ax, "Curva de compactación Proctor", "Humedad de moldeo (%)", "Densidad seca (g/cm³)"
    )
    ax.legend(
        fontsize=6.8,
        loc="upper left",
        bbox_to_anchor=(1.01, 1.0),
        borderaxespad=0.0,
        framealpha=0.95,
    )
    ax.tick_params(axis="x", labelsize=7.5)
    ax.tick_params(axis="y", labelsize=7.5)
    fig.subplots_adjust(right=0.70)
    return _a_png(fig)


def grafica_cbr(resultados) -> bytes | None:
    """Curvas carga-penetración de CBR."""
    if not resultados:
        return None
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    colores = [AZUL_OSCURO, AZUL, VIOLETA, VERDE, NARANJA, "#b45309"]
    dibujado = False

    # Caso 1: secuencia de ResultadoMoldeCBR (uso normal desde la UI)
    if isinstance(resultados, (list, tuple)):
        for i, resultado in enumerate(
            sorted(resultados, key=lambda r: getattr(r, "golpes", 0), reverse=True)
        ):
            pen = np.asarray(getattr(resultado, "penetracion_corregida_pulg", []), dtype=float)
            cargas = np.asarray(getattr(resultado, "cargas_lb", []), dtype=float)
            if len(pen) < 2 or len(pen) != len(cargas):
                continue
            color = colores[i % len(colores)]
            golpes = getattr(resultado, "golpes", "?")
            cbr_diseno = getattr(resultado, "cbr_diseno_pct", None)
            etiqueta = f"{golpes} golpes"
            if cbr_diseno is not None:
                etiqueta += f": CBR {cbr_diseno:.1f} %"
            ax.plot(pen, cargas, "o-", color=color, lw=1.5, ms=4, label=etiqueta)
            dibujado = True
    # Caso 2: dict nombre -> puntos (compatibilidad)
    elif isinstance(resultados, dict):
        for i, (nombre, puntos) in enumerate(resultados.items()):
            pts = [(x, y) for x, y in puntos if y is not None and np.isfinite(y)]
            if len(pts) < 2:
                continue
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            ax.plot(xs, ys, "o-", color=colores[i % len(colores)], lw=1.5, ms=5, label=str(nombre))
            dibujado = True

    if not dibujado:
        plt.close(fig)
        return None
    ax.axvline(0.1, color=GRIS, ls="--", lw=0.8, alpha=0.6)
    ax.axvline(0.2, color=GRIS, ls="--", lw=0.8, alpha=0.6)
    _configurar(ax, "Curvas CBR carga-penetración", "Penetración (pulg)", "Carga (lb)")
    ax.legend(
        fontsize=7, loc="upper left", bbox_to_anchor=(1.01, 1.0), borderaxespad=0.0, framealpha=0.95
    )
    fig.subplots_adjust(right=0.74)
    return _a_png(fig)


def grafica_corte_directo(resultado) -> bytes:
    """Envolvente de Mohr-Coulomb."""
    puntos = getattr(resultado, "puntos", None) or getattr(resultado, "especimenes", [])
    sigma = np.array([p.esfuerzo_normal_kg_cm2 for p in puntos], dtype=float)
    tau = np.array([p.esfuerzo_cortante_kg_cm2 for p in puntos], dtype=float)

    fig, ax = plt.subplots(figsize=(6.6, 4.2))
    ax.plot(
        sigma, tau, "o", color=AZUL, ms=8, mec=AZUL_OSCURO, mew=0.8, label="Especímenes", zorder=5
    )

    x_max = float(sigma.max() * 1.15) if len(sigma) else 1.0
    x = np.linspace(0, max(x_max, 0.1), 100)
    tan_phi = getattr(resultado, "tan_phi", None)
    if tan_phi is None:
        tan_phi = float(np.tan(np.radians(resultado.phi_grados)))
    y = resultado.cohesion_kg_cm2 + x * float(tan_phi)
    ax.plot(
        x,
        y,
        "-",
        color=ROJO,
        lw=1.8,
        label=f"τ = {resultado.cohesion_kg_cm2:.3f} + σ·tan({resultado.phi_grados:.1f}°)",
    )
    ax.fill_between(x, 0, y, color=AZUL, alpha=0.06)
    _configurar(
        ax,
        "Envolvente de Mohr-Coulomb",
        "Esfuerzo normal σ (kg/cm²)",
        "Esfuerzo cortante τ (kg/cm²)",
    )
    ax.set_xlim(left=0)
    ax.set_ylim(bottom=0)
    ax.legend(fontsize=7.2, loc="upper left", framealpha=0.95)
    return _a_png(fig)


def grafica_compresion(resultado: ResultadoCompresion) -> bytes:
    """Curva esfuerzo-deformación unitaria."""
    puntos = [(p.deformacion_unitaria_pct, p.esfuerzo_kg_cm2) for p in resultado.puntos]
    deformacion = np.array([p[0] for p in puntos], dtype=float)
    esfuerzo = np.array([p[1] for p in puntos], dtype=float)

    fig, ax = plt.subplots(figsize=(6.8, 4.2))
    ax.plot(deformacion, esfuerzo, "o-", color=AZUL, lw=1.6, ms=4)
    ax.plot(
        [resultado.deformacion_falla_pct],
        [resultado.qu_kg_cm2],
        "s",
        color=ROJO,
        ms=8,
        label=f"qu = {resultado.qu_kg_cm2:.3f} kg/cm²",
        zorder=5,
    )
    _configurar(ax, "Compresión no confinada", "Deformación unitaria ε (%)", "Esfuerzo σ (kg/cm²)")
    ax.legend(fontsize=7.5, loc="best")
    return _a_png(fig)


def grafica_consolidacion(resultado: ResultadoConsolidacion) -> bytes:
    """Curva e-log sigma de carga y descarga."""
    fig, ax = plt.subplots(figsize=(7.4, 4.8))
    for fase, color, marcador in (("Carga", AZUL_OSCURO, "o"), ("Descarga", VIOLETA, "s")):
        pts = [p for p in resultado.puntos if p.fase == fase]
        if not pts:
            continue
        presion = np.asarray([x.presion_kg_cm2 for x in pts], dtype=float)
        relacion = np.asarray([x.relacion_vacios for x in pts], dtype=float)
        ax.semilogx(
            presion, relacion, marker=marcador, ls="-", color=color, lw=1.5, ms=5, label=fase
        )
    ax.invert_yaxis()
    _configurar(
        ax,
        "Consolidación unidimensional",
        "Presión efectiva (kg/cm², escala log)",
        "Relación de vacíos, e",
    )
    ax.legend(
        fontsize=7, loc="upper left", bbox_to_anchor=(1.01, 1.0), borderaxespad=0.0, framealpha=0.95
    )
    fig.subplots_adjust(right=0.78)
    _limpiar_ticks_log_x(ax)
    return _a_png(fig)


def grafica_densidad_campo(resultado: ResultadoDensidadCampo) -> bytes:
    """Comparación entre MDD de laboratorio y densidad seca de campo."""
    fig, ax = plt.subplots(figsize=(5.8, 3.8))
    if resultado.mdd_g_cm3 is None:
        ax.bar(["Densidad seca\nde campo"], [resultado.densidad_seca_g_cm3], color=AZUL, width=0.45)
        ax.text(
            0,
            resultado.densidad_seca_g_cm3,
            f"{resultado.densidad_seca_g_cm3:.3f}",
            ha="center",
            va="bottom",
            fontsize=9,
        )
    else:
        etiquetas = ["Densidad seca\ncampo", "MDD\nlaboratorio"]
        valores = [resultado.densidad_seca_g_cm3, resultado.mdd_g_cm3]
        barras = ax.bar(etiquetas, valores, color=[AZUL, VERDE], width=0.45)
        for barra, valor in zip(barras, valores, strict=True):
            ax.text(
                barra.get_x() + barra.get_width() / 2,
                valor,
                f"{valor:.3f}",
                ha="center",
                va="bottom",
                fontsize=9,
            )
        grado = getattr(
            resultado,
            "compactacion_relativa_pct",
            getattr(resultado, "grado_compactacion_pct", None),
        )
        if grado is not None:
            ax.set_title(
                f"Grado de compactación = {grado:.1f} %",
                fontsize=10,
                fontweight="bold",
                color="#1e293b",
                pad=8,
            )
    _configurar(ax, "Densidad de campo", "", "Densidad seca (g/cm³)")
    return _a_png(fig)


# Alias de compatibilidad
grafica_plasticidad = grafica_carta_plasticidad
