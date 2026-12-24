"""Generación del informe geotécnico en memoria (ReportLab).

El PDF se construye íntegramente en un ``io.BytesIO``; no se escribe ningún
archivo en el servidor. Todo texto proveniente del usuario o de los resultados
se escapa antes de entregarlo a ``Paragraph`` para evitar inyección de marcado.

El informe separa de forma explícita:

* resultados automáticos y su estado de validez;
* ensayos pendientes;
* conclusiones automáticas, estrictamente descriptivas;
* observaciones del profesional responsables, que no se generan solas.
"""

from __future__ import annotations

import dataclasses
import hashlib
import io
import json
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFError, TTFont
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus import Image as RLImage

from core.atterberg import (
    ResultadoLimiteLiquido,
    ResultadoLimitePlastico,
    ResultadoNoPlastico,
    calcular_indice_plasticidad,
    limites_para_reporte,
)
from core.cbr import ResultadoMoldeCBR
from core.clasificacion import ResultadoAASHTO, ResultadoSUCS
from core.compresion import ResultadoCompresion
from core.consolidacion import ResultadoConsolidacion
from core.corte_directo import ResultadoCorteDirecto
from core.densidad_campo import ResultadoDensidadCampo
from core.granulometria import SERIE_FORMATO_LABORATORIO, ResultadoGranulometria
from core.gravedad_especifica import FUENTE_DENSIDAD_AGUA, ResultadoGravedadEspecifica
from core.humedad import ResultadoHumedad
from core.proctor import ResultadoProctor
from services.graficas import grafica_carta_plasticidad
from utils.excepciones import GeoLabError, ValidacionError
from utils.formato import decimal_visible

_log = logging.getLogger(__name__)

AZUL = colors.HexColor("#0f172a")
AZUL_MEDIO = colors.HexColor("#1d4ed8")
GRIS = colors.HexColor("#475569")
GRIS_CLARO = colors.HexColor("#e2e8f0")
FONDO = colors.HexColor("#f8fafc")
ROJO = colors.HexColor("#b91c1c")


@dataclass(frozen=True)
class MetadatosInforme:
    """Datos de portada y trazabilidad del informe."""

    proyecto: str
    solicitante: str = ""
    ubicacion: str = ""
    responsable: str = ""
    muestra: str = ""
    calicata: str = ""
    profundidad: str = ""
    fecha_ensayo: str = ""
    observaciones: str = ""
    modo_demo: bool = False


@dataclass(frozen=True)
class DefinicionEnsayo:
    """Metadatos de presentación de un ensayo."""

    clave: str
    titulo: str
    norma: str
    orden: int
    obligatorio: bool = False


ENSAYOS: tuple[DefinicionEnsayo, ...] = (
    DefinicionEnsayo("humedad", "Contenido de humedad natural", "ASTM D2216 / NTP 339.127", 1),
    DefinicionEnsayo("granulometria", "Análisis granulométrico", "ASTM D6913 / NTP 339.128", 2),
    DefinicionEnsayo("limite_liquido", "Límite líquido", "ASTM D4318 / NTP 339.129", 3),
    DefinicionEnsayo(
        "limite_plastico", "Límite plástico e índice de plasticidad", "ASTM D4318 / NTP 339.129", 4
    ),
    DefinicionEnsayo("sucs", "Clasificación SUCS", "ASTM D2487", 5),
    DefinicionEnsayo("aashto", "Clasificación AASHTO", "AASHTO M 145 / ASTM D3282", 6),
    DefinicionEnsayo(
        "gravedad_especifica",
        "Gravedad específica de sólidos (Gs)",
        "ASTM D854 / NTP 339.131",
        7,
    ),
    DefinicionEnsayo("proctor", "Compactación Proctor", "ASTM D698 / D1557", 8),
    DefinicionEnsayo("cbr", "Ensayo CBR", "ASTM D1883 / NTP 339.145", 9),
    DefinicionEnsayo("corte_directo", "Corte directo", "ASTM D3080 / NTP 339.171", 10),
    DefinicionEnsayo("compresion", "Compresión no confinada", "ASTM D2166 / NTP 339.167", 11),
    DefinicionEnsayo(
        "consolidacion", "Consolidación unidimensional", "ASTM D2435 / NTP 339.154", 12
    ),
    DefinicionEnsayo(
        "densidad_campo", "Densidad de campo (cono de arena)", "ASTM D1556 / NTP 339.143", 13
    ),
)

CLAVES_ACADEMICAS = (
    "humedad",
    "granulometria",
    "limite_liquido",
    "limite_plastico",
    "gravedad_especifica",
    "sucs",
    "aashto",
)
ENSAYOS_ACADEMICOS = tuple(
    next(d for d in ENSAYOS if d.clave == clave) for clave in CLAVES_ACADEMICAS
)


def estado_resultado(resultado: object | None) -> str:
    if resultado is None:
        return "Pendiente / no registrado"
    if not getattr(resultado, "determinado", True):
        return "Indeterminado"
    if isinstance(resultado, ResultadoGranulometria) and not resultado.balance_cerrado:
        return "Procesado con balance pendiente"
    if not getattr(resultado, "valido", True):
        return "Procesado con observaciones"
    return "Procesado"


def _registrar_fuentes() -> tuple[str, str]:
    """Registra una fuente Unicode y devuelve ``(normal, negrita)``."""
    candidatos: list[tuple[Path, Path]] = []
    try:
        from matplotlib import get_data_path

        base = Path(get_data_path()) / "fonts" / "ttf"
        candidatos.append((base / "DejaVuSans.ttf", base / "DejaVuSans-Bold.ttf"))
    except ImportError:  # matplotlib es una dependencia; se usa la fuente del sistema
        _log.info("Matplotlib no está disponible para localizar DejaVuSans.")
    candidatos.extend(
        [
            (Path("C:/Windows/Fonts/DejaVuSans.ttf"), Path("C:/Windows/Fonts/DejaVuSans-Bold.ttf")),
            (
                Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
                Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
            ),
        ]
    )
    for normal, negrita in candidatos:
        if normal.exists():
            try:
                pdfmetrics.registerFont(TTFont("GeoLabSans", str(normal)))
                if negrita.exists():
                    pdfmetrics.registerFont(TTFont("GeoLabSans-Bold", str(negrita)))
                    return "GeoLabSans", "GeoLabSans-Bold"
                return "GeoLabSans", "GeoLabSans"
            except (TTFError, OSError) as exc:
                _log.warning("No se pudo registrar la fuente %s: %s", normal, exc)
                continue
    _log.info("Se usará Helvetica porque no se encontró una fuente Unicode utilizable.")
    return "Helvetica", "Helvetica-Bold"


def _estilos() -> dict[str, ParagraphStyle]:
    normal, negrita = _registrar_fuentes()
    base = getSampleStyleSheet()
    return {
        "normal": ParagraphStyle(
            "GLNormal",
            parent=base["BodyText"],
            fontName=normal,
            fontSize=9.2,
            leading=12.5,
            textColor=colors.HexColor("#1e293b"),
            alignment=TA_JUSTIFY,
            spaceAfter=4,
        ),
        "small": ParagraphStyle(
            "GLSmall",
            parent=base["BodyText"],
            fontName=normal,
            fontSize=7.6,
            leading=9.8,
            textColor=GRIS,
        ),
        "title": ParagraphStyle(
            "GLTitle",
            parent=base["Title"],
            fontName=negrita,
            fontSize=18,
            leading=22,
            textColor=AZUL,
            alignment=TA_LEFT,
            spaceAfter=2,
        ),
        "subtitle": ParagraphStyle(
            "GLSubtitle",
            parent=base["Heading2"],
            fontName=normal,
            fontSize=10,
            leading=13,
            textColor=GRIS,
            spaceAfter=10,
        ),
        "h1": ParagraphStyle(
            "GLH1",
            parent=base["Heading1"],
            fontName=negrita,
            fontSize=13,
            leading=16,
            textColor=AZUL,
            spaceBefore=10,
            spaceAfter=5,
        ),
        "h2": ParagraphStyle(
            "GLH2",
            parent=base["Heading2"],
            fontName=negrita,
            fontSize=10.5,
            leading=13,
            textColor=AZUL_MEDIO,
            spaceBefore=8,
            spaceAfter=4,
        ),
        "cell": ParagraphStyle(
            "GLCell",
            parent=base["BodyText"],
            fontName=normal,
            fontSize=7.6,
            leading=9.5,
            textColor=colors.HexColor("#1e293b"),
        ),
        "cell_bold": ParagraphStyle(
            "GLCellBold",
            parent=base["BodyText"],
            fontName=negrita,
            fontSize=7.6,
            leading=9.5,
            textColor=colors.HexColor("#1e293b"),
        ),
        "center": ParagraphStyle(
            "GLCenter",
            parent=base["BodyText"],
            fontName=normal,
            fontSize=8,
            leading=10,
            textColor=GRIS,
            alignment=TA_CENTER,
        ),
    }


def _escapar(texto: object) -> str:
    """Escapa el marcado XML de ReportLab sin depender de un parser XML."""
    return str(texto).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _p(texto: object, estilo: ParagraphStyle) -> Paragraph:
    """Escapa todo el texto y crea un párrafo seguro."""
    return Paragraph(_escapar(texto), estilo)


def _fmt(valor: object, decimales: int = 3, sufijo: str = "") -> str:
    if valor is None:
        return "No determinable"
    if isinstance(valor, bool):
        return "Sí" if valor else "No"
    if isinstance(valor, (int, float)):
        return decimal_visible(valor, decimales) + sufijo
    return str(valor)


def _formatear_lecturas(clave: str, lecturas: list[list[object]]) -> list[list[object]]:
    """Formatea las lecturas en la copia que va al PDF."""
    encabezado, *registros = lecturas
    filas = [encabezado]
    for fila in registros:
        celdas = []
        for columna, valor in zip(encabezado, fila, strict=True):
            etiqueta = str(fila[0]) if columna == "Valor" else str(columna)
            if valor is None:
                celda = "Sin dato"
            elif clave == "limite_liquido" and etiqueta == "Golpes (N)":
                celda = _fmt(valor, 0)
            elif clave in {
                "humedad",
                "limite_liquido",
                "limite_plastico",
                "gravedad_especifica",
            } and etiqueta.endswith((" (g)", " (%)")):
                celda = _fmt(valor, 2)
            elif clave in {"sucs", "aashto"} and columna == "Valor":
                # LL e IP automáticos llegan en enteros de reporte.
                celda = _fmt(
                    valor, 0 if etiqueta in {"LL (%)", "IP (%)"} and isinstance(valor, int) else 2
                )
            else:
                celda = valor
            celdas.append(celda)
        filas.append(celdas)
    return filas


def _tabla(
    filas: list[list[object]],
    estilos: dict[str, ParagraphStyle],
    *,
    anchos: list[float] | None = None,
    encabezado: bool = True,
    alturas: list[float | None] | None = None,
) -> Table:
    datos = []
    estilo_encabezado = ParagraphStyle(
        "GLEncabezadoTabla", parent=estilos["cell_bold"], textColor=colors.white
    )
    for i, fila in enumerate(filas):
        estilo_celda = estilo_encabezado if encabezado and i == 0 else estilos["cell"]
        datos.append([_p(c, estilo_celda) for c in fila])
    tabla = Table(
        datos, colWidths=anchos, rowHeights=alturas, hAlign="LEFT", repeatRows=int(encabezado)
    )
    comandos = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, GRIS_CLARO),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    if encabezado:
        comandos.extend(
            [
                ("BACKGROUND", (0, 0), (-1, 0), AZUL),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ]
        )
    else:
        comandos.append(("BACKGROUND", (0, 0), (-1, -1), FONDO))
    tabla.setStyle(TableStyle(comandos))
    return tabla


def _imagen(png: bytes, max_ancho: float = 16.0 * cm) -> RLImage | None:
    if not png:
        return None
    from PIL import Image as PILImage
    from PIL import UnidentifiedImageError

    try:
        with PILImage.open(io.BytesIO(png)) as imagen:
            ancho_px, alto_px = imagen.size
        alto = max_ancho * alto_px / ancho_px
        return RLImage(io.BytesIO(png), width=max_ancho, height=min(alto, 11.5 * cm))
    except (UnidentifiedImageError, OSError, ValueError, ZeroDivisionError) as exc:
        _log.warning("Se omitió una figura no válida en el informe: %s", exc)
        return None


def _resumen_y_detalle(
    clave: str,
    resultado: object,
) -> tuple[list[tuple[str, str]], list[list[object]], list[str], bool]:
    """Devuelve resumen, tabla, advertencias y validez de un resultado."""
    resumen: list[tuple[str, str]] = []
    tabla: list[list[object]] = []
    advertencias: list[str] = []
    valido = True

    if isinstance(resultado, ResultadoHumedad):
        resumen = [
            ("Humedad promedio", _fmt(resultado.promedio_pct, 2, " %")),
            ("Desviación estándar", _fmt(resultado.desviacion_pct, 2, " %")),
            ("Especímenes", str(resultado.n_especimenes)),
        ]
        tabla = [["Espécimen", "Masa de agua (g)", "Masa de sólidos (g)", "Humedad (%)"]]
        tabla += [
            [
                e.identificacion,
                _fmt(e.masa_agua_g, 2),
                _fmt(e.masa_solidos_g, 2),
                _fmt(e.humedad_pct, 2),
            ]
            for e in resultado.especimenes
        ]
        advertencias = list(resultado.advertencias)
    elif isinstance(resultado, ResultadoGranulometria):
        grava, arena, finos = resultado.fracciones_experimentales
        cortes = resultado.tamices_experimentales
        resumen = [
            ("Grava experimental", _fmt(grava, 2, " %")),
            ("Arena experimental", _fmt(arena, 2, " %")),
            ("Finos experimentales", _fmt(finos, 2, " %")),
            ("Serie de tamices", resultado.serie_tamices or "Sin serie registrada"),
            (
                "Procedimiento",
                "Lavado previo y tamizado seco" if resultado.lavado_previo else "Tamizado seco",
            ),
            ("Masa seca inicial", _fmt(resultado.peso_total_g, 2, " g")),
            ("Suma retenida en tamices", _fmt(resultado.suma_retenida_g, 2, " g")),
            (
                "Masa de fondo medida",
                _fmt(resultado.masa_pan_g, 2, " g") if resultado.fondo_medido else "Sin dato",
            ),
            (
                "Remanente estimado" if not resultado.fondo_medido else "Diferencia de tamizado",
                _fmt(
                    resultado.masa_pan_g
                    if not resultado.fondo_medido
                    else resultado.diferencia_masa_g,
                    2,
                    " g",
                ),
            ),
            *[
                (
                    f"Pasa N° {numero}" + (f" ({punto.abertura_mm:.3f} mm)" if punto else ""),
                    _fmt(punto.pct_pasa, 2, " %")
                    + (f" · {resultado.origen_pasante(punto.abertura_mm)}" if numero == 200 else "")
                    if punto
                    else "No determinable",
                )
                for numero, punto in cortes.items()
            ],
            ("D10", _fmt(resultado.d10, 2, " mm")),
            ("D30", _fmt(resultado.d30, 2, " mm")),
            ("D60", _fmt(resultado.d60, 2, " mm")),
            ("Cu · Uniformidad", _fmt(resultado.cu, 2)),
            ("Cc · Curvatura", _fmt(resultado.cc, 2)),
        ]
        if resultado.lavado_previo:
            resumen[6:6] = [
                (
                    "Masa seca posterior al lavado",
                    _fmt(resultado.masa_seca_post_lavado_g, 2, " g"),
                ),
                (
                    "Finos retirados por lavado",
                    f"{_fmt(resultado.masa_finos_lavado_g, 2, ' g')} · {resultado.origen_finos_lavado}",
                ),
                (
                    "Diferencia de lavado",
                    "Sin pesada separada"
                    if resultado.diferencia_lavado_g is None
                    else _fmt(resultado.diferencia_lavado_g, 2, " g"),
                ),
            ]
        tabla = [
            [
                "Tamiz o fondo",
                "Abertura (mm)",
                "Masa (g)",
                "Retenido (%)",
                "Acumulado (%)",
                "Pasa (%)",
            ]
        ]
        tabla += [
            [
                p.tamiz,
                _fmt(p.abertura_mm, 3),
                _fmt(p.peso_retenido_g, 2),
                _fmt(p.pct_retenido, 2),
                _fmt(p.pct_retenido_acumulado, 2),
                _fmt(p.pct_pasa, 2),
            ]
            for p in resultado.puntos
        ]
        if resultado.fondo_medido:
            tabla.append(
                [
                    "Fondo medido",
                    "—",
                    _fmt(resultado.masa_pan_g, 2),
                    _fmt(100 * resultado.masa_pan_g / resultado.peso_total_g, 2),
                    "—",
                    "—",
                ]
            )
        advertencias = list(resultado.advertencias)
        if (
            resultado.serie_tamices == SERIE_FORMATO_LABORATORIO
            and resultado.balance_cerrado
            and resultado.corte_n200_para_clasificacion()[0] is not None
        ):
            advertencias = [
                a for a in advertencias if not a.startswith("N° 200 registrado a 0.074 mm.")
            ]
        for numero, abertura, pasante in resultado.pasantes_referencia:
            if (
                numero in (4, 10, 40)
                and pasante is not None
                and (cortes[numero] is None or cortes[numero].abertura_mm != abertura)
            ):
                resumen.append(
                    (
                        f"Pasa nominal N° {numero} ({abertura:.3f} mm)",
                        f"{_fmt(pasante, 2, ' %')} · {resultado.origen_pasante(abertura)}",
                    )
                )
        if (
            resultado.balance_cerrado
            and resultado.abertura_n200_mm != 0.075
            and resultado.serie_tamices != SERIE_FORMATO_LABORATORIO
        ):
            nominal, origen, _ = resultado.corte_nominal_n200()
            resumen.append(
                ("Pasa nominal N° 200 (0.075 mm)", f"{_fmt(nominal, 2, ' %')} · {origen}")
            )
        valido = resultado.valido and resultado.balance_cerrado
    elif isinstance(resultado, ResultadoGravedadEspecifica):
        resumen = [
            ("Gs a T del ensayo", _fmt(resultado.gs_ensayo, 3)),
            ("Gs corregido a 20 °C", _fmt(resultado.gs_20c, 3)),
            ("Factor K", _fmt(resultado.factor_k, 5)),
            ("Temperatura del ensayo", _fmt(resultado.temperatura_c, 1, " °C")),
            ("Densidad del agua a T", _fmt(resultado.densidad_agua_g_cm3, 5, " g/cm³")),
            ("Fuente de la densidad del agua", FUENTE_DENSIDAD_AGUA),
            ("Resultado válido", _fmt(resultado.valido)),
        ]
        advertencias = list(resultado.advertencias)
        if resultado.motivo:
            advertencias.append(resultado.motivo)
        valido = resultado.valido
    elif isinstance(resultado, ResultadoLimiteLiquido):
        resumen = [
            (
                "Límite líquido LL experimental",
                _fmt(resultado.limite_liquido_pct, 2, " %"),
            ),
            ("Pendiente m", _fmt(resultado.pendiente, 6)),
            ("Intercepto b", _fmt(resultado.intercepto, 6, " %")),
            ("R² del ajuste", _fmt(resultado.r2, 3)),
            ("Determinaciones", str(resultado.n_puntos)),
        ]
        tabla = [["Golpes (N)", "Humedad (%)"]]
        tabla += [[str(int(n)), _fmt(w, 2)] for n, w in resultado.puntos]
        advertencias = list(resultado.advertencias)
    elif isinstance(resultado, ResultadoLimitePlastico):
        resumen = [
            (
                "Límite plástico LP experimental",
                _fmt(resultado.limite_plastico_pct, 2, " %"),
            ),
            ("Desviación estándar", _fmt(resultado.desviacion_pct, 2, " %")),
            ("Determinaciones", str(resultado.n_puntos)),
        ]
        advertencias = list(resultado.advertencias)
    elif isinstance(resultado, ResultadoNoPlastico):
        resumen = [("Condición registrada", "No plástica (NP)"), ("Índice de plasticidad IP", "NP")]
    elif isinstance(resultado, ResultadoSUCS):
        resumen = [
            ("Símbolo SUCS", resultado.simbolo),
            ("Descripción", resultado.descripcion),
            ("Determinado", _fmt(resultado.determinado)),
        ]
        if resultado.motivo:
            advertencias.append(resultado.motivo)
        valido = resultado.determinado
    elif isinstance(resultado, ResultadoAASHTO):
        resumen = [
            ("Grupo AASHTO", resultado.simbolo),
            ("Descripción", resultado.descripcion),
            ("Índice de grupo", _fmt(resultado.indice_grupo, 0)),
            ("Determinado", _fmt(resultado.determinado)),
        ]
        if resultado.motivo:
            advertencias.append(resultado.motivo)
        valido = resultado.determinado
    elif isinstance(resultado, ResultadoProctor):
        resumen = [
            ("Tipo", resultado.tipo),
            ("MDD", _fmt(resultado.mdd_g_cm3, 3, " g/cm³")),
            ("OMC", _fmt(resultado.omc_pct, 1, " %")),
            ("R² del ajuste", _fmt(resultado.r2, 3)),
            ("Resultado válido", _fmt(resultado.valido)),
        ]
        tabla = [["Humedad (%)", "Densidad húmeda (g/cm³)", "Densidad seca (g/cm³)", "ZAV (g/cm³)"]]
        tabla += [
            [
                _fmt(p.humedad_pct, 2),
                _fmt(p.densidad_humeda_g_cm3, 3),
                _fmt(p.densidad_seca_g_cm3, 3),
                _fmt(p.zav_g_cm3, 3),
            ]
            for p in resultado.puntos
        ]
        advertencias = list(resultado.advertencias)
        if resultado.motivo:
            advertencias.append(resultado.motivo)
        valido = resultado.valido
    elif isinstance(resultado, tuple) and clave == "cbr":
        valido = all(isinstance(r, ResultadoMoldeCBR) for r in resultado)
        resumen = [("Moldes procesados", str(len(resultado)))]
        tabla = [
            ["Golpes", 'CBR 0.1" (%)', 'CBR 0.2" (%)', "CBR diseño (%)", "Densidad seca (g/cm³)"]
        ]
        tabla += [
            [
                str(r.golpes),
                _fmt(r.cbr_01_pct, 1),
                _fmt(r.cbr_02_pct, 1),
                _fmt(r.cbr_diseno_pct, 1),
                _fmt(r.densidad_seca_g_cm3, 3),
            ]
            for r in resultado
        ]
        for r in resultado:
            advertencias.extend(r.advertencias)
    elif isinstance(resultado, ResultadoCorteDirecto):
        resumen = [
            ("Cohesión c", _fmt(resultado.cohesion_kg_cm2, 3, " kg/cm²")),
            ("Ángulo de fricción φ", _fmt(resultado.phi_grados, 1, " °")),
            ("tan φ", _fmt(resultado.tan_phi, 4)),
            ("R² del ajuste", _fmt(resultado.r2, 3)),
            ("Resultado válido", _fmt(resultado.valido)),
        ]
        tabla = [["Espécimen", "σn (kg/cm²)", "Fuerza (kg)", "Área (cm²)", "τ (kg/cm²)"]]
        tabla += [
            [
                p.identificacion,
                _fmt(p.esfuerzo_normal_kg_cm2, 3),
                _fmt(p.fuerza_cortante_kg, 2),
                _fmt(p.area_cm2, 2),
                _fmt(p.esfuerzo_cortante_kg_cm2, 3),
            ]
            for p in resultado.puntos
        ]
        advertencias = list(resultado.advertencias)
        if resultado.motivo:
            advertencias.append(resultado.motivo)
        valido = resultado.valido
    elif isinstance(resultado, ResultadoCompresion):
        resumen = [
            ("qu", _fmt(resultado.qu_kg_cm2, 3, " kg/cm²")),
            ("cu = qu/2", _fmt(resultado.cu_kg_cm2, 3, " kg/cm²")),
            ("Deformación de falla", _fmt(resultado.deformacion_falla_pct, 2, " %")),
            ("Consistencia", resultado.consistencia),
            ("Falla definida", _fmt(resultado.falla_definida)),
        ]
        advertencias = list(resultado.advertencias)
    elif isinstance(resultado, ResultadoConsolidacion):
        resumen = [
            ("Cc", _fmt(resultado.cc, 4)),
            ("Cs", _fmt(resultado.cs, 4) if resultado.cs is not None else "No determinable"),
            ("e0", _fmt(resultado.e0, 3)),
            ("Compresibilidad", resultado.compresibilidad),
        ]
        advertencias = list(resultado.advertencias)
        if resultado.motivo_cs:
            advertencias.append(resultado.motivo_cs)
    elif isinstance(resultado, ResultadoDensidadCampo):
        resumen = [
            ("Ubicación", resultado.ubicacion or "No indicada"),
            ("Densidad húmeda", _fmt(resultado.densidad_humeda_g_cm3, 3, " g/cm³")),
            ("Densidad seca", _fmt(resultado.densidad_seca_g_cm3, 3, " g/cm³")),
            ("Humedad", _fmt(resultado.humedad_pct, 2, " %")),
            ("Volumen del hueco", _fmt(resultado.volumen_hueco_cm3, 1, " cm³")),
            (
                "Compactación relativa",
                _fmt(resultado.compactacion_relativa_pct, 1, " %")
                if resultado.compactacion_relativa_pct is not None
                else "No calculada",
            ),
        ]
        advertencias = list(resultado.advertencias)
        valido = resultado.compactacion_relativa_pct is not None
    else:
        resumen = [("Estado", "Resultado no reconocido por el generador de informes.")]
        valido = False

    return resumen, tabla, advertencias, valido


def _conclusion_automatica(clave: str, resultado: object) -> str:
    """Conclusión factual, sin recomendaciones ni juicios de aptitud."""
    if isinstance(resultado, ResultadoHumedad):
        return f"El contenido de humedad promedio determinado es {_fmt(resultado.promedio_pct, 2, ' %')} ({resultado.n_especimenes} especímenes)."
    if isinstance(resultado, ResultadoGranulometria):
        if not resultado.balance_cerrado:
            return "Se calculó una granulometría provisional con balance de masas sin verificar."
        grava, arena, finos = resultado.fracciones_experimentales
        if grava is None or arena is None or finos is None:
            return "No fue posible determinar las fracciones granulométricas principales por falta de tamices de referencia."
        return (
            f"La muestra contiene {_fmt(grava, 2, ' %')} de grava, "
            f"{_fmt(arena, 2, ' %')} de arena y {_fmt(finos, 2, ' %')} de finos en los cortes registrados."
        )
    if isinstance(resultado, ResultadoGravedadEspecifica):
        if resultado.valido:
            return (
                f"La gravedad específica de sólidos corregida a 20 °C es "
                f"{_fmt(resultado.gs_20c, 3)} (ensayo a {resultado.temperatura_c:.1f} °C)."
            )
        return "El resultado de gravedad específica no cumple el intervalo físico y no se acepta."
    if isinstance(resultado, ResultadoLimiteLiquido):
        return f"El límite líquido ajustado a 25 golpes es {_fmt(resultado.limite_liquido_pct, 2, ' %')}."
    if isinstance(resultado, ResultadoLimitePlastico):
        return f"El límite plástico promedio es {_fmt(resultado.limite_plastico_pct, 2, ' %')}."
    if isinstance(resultado, ResultadoNoPlastico):
        return "Se registró la condición no plástica (NP) observada en el ensayo."
    if isinstance(resultado, ResultadoSUCS):
        if resultado.determinado:
            return f"La clasificación SUCS determinada es {resultado.simbolo} ({resultado.descripcion})."
        return "La clasificación SUCS no pudo determinarse con los datos disponibles."
    if isinstance(resultado, ResultadoAASHTO):
        if resultado.determinado:
            return f"La clasificación AASHTO determinada es {resultado.simbolo}, con índice de grupo {resultado.indice_grupo}."
        return "La clasificación AASHTO no pudo determinarse con los datos disponibles."
    if isinstance(resultado, ResultadoProctor):
        if resultado.valido:
            return f"Se determinó una MDD de {resultado.mdd_g_cm3:.3f} g/cm³ y una OMC de {resultado.omc_pct:.1f} %."
        return "El ajuste Proctor no cumple las condiciones de validez; no se reporta MDD/OMC como resultado aceptado."
    if isinstance(resultado, tuple) and clave == "cbr":
        valores = ", ".join(f"{r.golpes} golpes: {r.cbr_diseno_pct:.1f} %" for r in resultado)
        return f"Los CBR de diseño calculados son: {valores}."
    if isinstance(resultado, ResultadoCorteDirecto):
        if resultado.valido:
            return f"La envolvente ajustada presenta c = {resultado.cohesion_kg_cm2:.3f} kg/cm² y φ = {resultado.phi_grados:.1f}°."
        return "La envolvente de corte no cumple las condiciones de validez; los parámetros no se aceptan como resultado."
    if isinstance(resultado, ResultadoCompresion):
        return f"La resistencia a compresión no confinada es qu = {resultado.qu_kg_cm2:.3f} kg/cm² y la consistencia descriptiva es {resultado.consistencia.lower()}."
    if isinstance(resultado, ResultadoConsolidacion):
        cs = f"{resultado.cs:.4f}" if resultado.cs is not None else "no determinable"
        return f"El índice de compresión es Cc = {resultado.cc:.4f} y el índice de descarga es Cs = {cs}."
    if isinstance(resultado, ResultadoDensidadCampo):
        extra = ""
        if resultado.compactacion_relativa_pct is not None:
            extra = f" La compactación relativa respecto de la MDD es {resultado.compactacion_relativa_pct:.1f} %."
        return f"La densidad seca de campo es {resultado.densidad_seca_g_cm3:.3f} g/cm³.{extra}"
    return "Resultado no reconocido."


def _payload_hash(
    metadatos: MetadatosInforme,
    resultados: dict[str, object],
    entradas: dict[str, list[list[object]]],
) -> str:
    def convertir(obj: object):
        if dataclasses.is_dataclass(obj):
            return dataclasses.asdict(obj)  # type: ignore[arg-type]
        if isinstance(obj, tuple):
            return [convertir(v) for v in obj]
        if isinstance(obj, dict):
            return {str(k): convertir(v) for k, v in obj.items()}
        return obj

    contenido = {
        "metadatos": dataclasses.asdict(metadatos),
        "resultados": {k: convertir(v) for k, v in resultados.items()},
        "entradas": entradas,
    }
    texto = json.dumps(contenido, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def generar_informe_pdf(
    metadatos: MetadatosInforme,
    resultados: dict[str, object],
    figuras: dict[str, bytes] | None = None,
    *,
    version: str = "3.0",
    ensayos: tuple[DefinicionEnsayo, ...] = ENSAYOS,
    entradas: dict[str, list[list[object]]] | None = None,
) -> bytes:
    """Genera el informe PDF y devuelve sus bytes.

    Args:
        metadatos: portada, muestra y observaciones profesionales.
        resultados: mapa clave → resultado del motor de cálculo.
        figuras: mapa clave → PNG en bytes.
        version: versión del software para trazabilidad.
        ensayos: catálogo que define el contenido y el orden del informe.
        entradas: tablas de lecturas usadas al guardar cada resultado.

    Raises:
        GeoLabError: si ReportLab no puede construir el documento.
    """
    figuras = figuras or {}
    definiciones_con_resultado = [d for d in ensayos if d.clave in resultados]
    procesados = [d.clave for d in definiciones_con_resultado]
    resultados = {clave: resultados[clave] for clave in procesados}
    entradas = {clave: tabla for clave, tabla in (entradas or {}).items() if clave in resultados}
    normal, negrita = _registrar_fuentes()
    estilos = _estilos()
    hash_doc = _payload_hash(metadatos, resultados, entradas)
    ahora = datetime.now().astimezone()
    identificador = f"GL-{ahora:%Y%m%d-%H%M%S}-{hash_doc[:8]}"
    buffer = io.BytesIO()

    try:
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=1.8 * cm,
            rightMargin=1.8 * cm,
            topMargin=1.7 * cm,
            bottomMargin=1.8 * cm,
            title=f"Informe geotécnico {identificador}",
            author="GeoLab Suite",
            subject=metadatos.proyecto,
        )

        def pie_pagina(canvas, documento):
            canvas.saveState()
            canvas.setStrokeColor(GRIS_CLARO)
            canvas.setLineWidth(0.4)
            canvas.line(1.8 * cm, 1.35 * cm, A4[0] - 1.8 * cm, 1.35 * cm)
            canvas.setFont(normal, 7)
            canvas.setFillColor(GRIS)
            marca_demo = " | Datos sintéticos" if metadatos.modo_demo else ""
            canvas.drawString(
                1.8 * cm, 1.0 * cm, f"GeoLab Suite | Informe {identificador}{marca_demo}"
            )
            canvas.drawRightString(A4[0] - 1.8 * cm, 1.0 * cm, f"Página {documento.page}")
            canvas.restoreState()

        story: list[object] = []
        story.append(_p("GeoLab Suite", estilos["subtitle"]))
        story.append(_p("Informe técnico de ensayos de laboratorio", estilos["title"]))
        modo = "DATOS DE DEMOSTRACIÓN" if metadatos.modo_demo else "DATOS REALES"
        story.append(
            _p(
                f"Documento generado automáticamente · {modo} · {ahora:%Y-%m-%d %H:%M:%S %Z}",
                estilos["small"],
            )
        )
        story.append(Spacer(1, 5))
        story.append(HRFlowable(width="100%", thickness=1.2, color=AZUL))
        story.append(Spacer(1, 8))

        portada = [
            ["Proyecto", metadatos.proyecto or "No indicado"],
            ["Solicitante", metadatos.solicitante or "No indicado"],
            ["Ubicación", metadatos.ubicacion or "No indicada"],
            ["Muestra / calicata", f"{metadatos.muestra or '—'} / {metadatos.calicata or '—'}"],
            ["Profundidad", metadatos.profundidad or "No indicada"],
            ["Fecha de ensayo", metadatos.fecha_ensayo or "No indicada"],
            ["Responsable", metadatos.responsable or "No indicado"],
            ["Identificador", identificador],
            ["Versión de software", version],
        ]
        story.append(_tabla(portada, estilos, anchos=[4.0 * cm, 12.8 * cm], encabezado=False))
        story.append(Spacer(1, 8))

        if metadatos.modo_demo:
            story.append(
                _p(
                    "Aviso: este informe contiene datos de demostración. No debe utilizarse "
                    "para diseño, construcción ni fines contractuales.",
                    estilos["small"],
                )
            )
            story.append(Spacer(1, 6))

        story.append(_p("1. Estado de los ensayos", estilos["h1"]))
        estado = [["Ensayo", "Norma", "Estado"]]
        for definicion in ensayos:
            estado.append(
                [
                    definicion.titulo,
                    definicion.norma,
                    estado_resultado(resultados.get(definicion.clave)),
                ]
            )
        story.append(_tabla(estado, estilos, anchos=[7.2 * cm, 6.2 * cm, 3.4 * cm]))

        if procesados:
            story.append(_p("2. Resultados de los ensayos procesados", estilos["h1"]))
            for numero, definicion in enumerate(definiciones_con_resultado, 1):
                clave = definicion.clave
                resultado = resultados[clave]
                resumen, tabla, advertencias, valido = _resumen_y_detalle(clave, resultado)
                lecturas = entradas.get(clave)
                pesadas_atterberg = (
                    clave in {"limite_liquido", "limite_plastico"}
                    and bool(lecturas)
                    and "Masa recipiente (g)" in lecturas[0]
                )
                if lecturas and pesadas_atterberg:
                    tabla = _formatear_lecturas(clave, lecturas)
                nota_reporte = None
                if isinstance(resultado, ResultadoLimiteLiquido) and not isinstance(
                    resultados.get("limite_plastico"), ResultadoLimitePlastico
                ):
                    nota_reporte = (
                        f"LL de reporte al entero · {round(resultado.limite_liquido_pct)} %."
                    )
                if isinstance(resultado, ResultadoLimitePlastico):
                    ll = resultados.get("limite_liquido")
                    ip_decimal = None
                    lp = resultado.limite_plastico_pct
                    nota_reporte = f"LP de reporte al entero · {round(lp)} %."
                    if isinstance(ll, ResultadoLimiteLiquido):
                        ll_entero, lp_entero, ip_entero = limites_para_reporte(
                            ll.limite_liquido_pct, lp
                        )
                        try:
                            ip_decimal = calcular_indice_plasticidad(ll.limite_liquido_pct, lp)
                        except ValidacionError as exc:
                            advertencias.append(str(exc))
                        if ip_entero is None:
                            advertencias.append(
                                "LL y LP al entero no permiten un IP positivo. Revise o confirme NP."
                            )
                        nota_reporte = (
                            f"Valores de reporte al entero · LL {_fmt(ll_entero, 0, ' %')}, "
                            f"LP {_fmt(lp_entero, 0, ' %')}, IP {_fmt(ip_entero, 0, ' %')}."
                        )
                    resumen.append(
                        ("Índice de plasticidad IP experimental", _fmt(ip_decimal, 2, " %"))
                    )
                encabezado_ensayo = [
                    _p(f"2.{numero}. {definicion.titulo}", estilos["h2"]),
                    _p(f"Referencia de método: {definicion.norma}", estilos["small"]),
                ]
                if isinstance(resultado, ResultadoGranulometria) and resultado.lavado_previo:
                    referencia_lavado = (
                        "ASTM D1140" if resultado.abertura_n200_mm == 0.075 else "MTC E 107"
                    )
                    encabezado_ensayo.append(
                        _p(f"Referencia para el lavado: {referencia_lavado}", estilos["small"])
                    )
                if clave == "aashto":
                    encabezado_ensayo.append(
                        _p(
                            "Se usan pasantes, LL e IP al entero más cercano. Los empates de redondeo se resuelven al par.",
                            estilos["small"],
                        )
                    )
                if not valido:
                    encabezado_ensayo.append(
                        _p(f"Estado: {estado_resultado(resultado)}", estilos["small"])
                    )
                for parrafo in encabezado_ensayo:
                    parrafo.keepWithNext = True
                story.extend(encabezado_ensayo)
                if (
                    lecturas
                    and not pesadas_atterberg
                    and clave not in {"granulometria", "limite_liquido"}
                ):
                    titulo_entradas = _p("Datos de entrada registrados", estilos["small"])
                    titulo_entradas.keepWithNext = True
                    story.append(titulo_entradas)
                    anchos_entrada = (
                        [4.8 * cm, 2.8 * cm, 9.2 * cm] if clave in {"sucs", "aashto"} else None
                    )
                    story.append(
                        _tabla(_formatear_lecturas(clave, lecturas), estilos, anchos=anchos_entrada)
                    )
                    story.append(Spacer(1, 4))
                if resumen:
                    filas = [["Parámetro", "Valor"]] + [[k, v] for k, v in resumen]
                    anchos = [6.0 * cm, 10.8 * cm]
                    if isinstance(resultado, ResultadoGranulometria):
                        filas = [["Parámetro", "Valor", "Parámetro", "Valor"]]
                        for izquierda, derecha in zip(resumen[::2], resumen[1::2], strict=False):
                            filas.append([*izquierda, *derecha])
                        if len(resumen) % 2:
                            filas.append([*resumen[-1], "", ""])
                        anchos = [3.85 * cm, 4.55 * cm] * 2
                    tabla_resumen = _tabla(filas, estilos, anchos=anchos)
                    story.append(tabla_resumen)
                if nota_reporte is not None:
                    story.append(_p(nota_reporte, estilos["small"]))
                if tabla:
                    story.append(Spacer(1, 4))
                    story.append(_tabla(tabla, estilos))
                notas = [_p(f"Advertencia: {aviso}", estilos["small"]) for aviso in advertencias]
                png = figuras.get(clave, b"")
                leyenda = f"Figura · {definicion.titulo}."
                if clave == "sucs" and lecturas:
                    parametros = {fila[0]: fila[1] for fila in lecturas[1:]}
                    ll, ip = parametros.get("LL (%)"), parametros.get("IP (%)")
                    if isinstance(ll, (int, float)) and isinstance(ip, (int, float)):
                        png = grafica_carta_plasticidad(ll, ip)
                        leyenda = (
                            f"Carta de plasticidad de Casagrande · LL = {ll:g} %, IP = {ip:g} %."
                        )
                imagen = _imagen(
                    png,
                    max_ancho=(15.5 if clave == "granulometria" else 12.0) * cm,
                )
                if imagen is not None:
                    story.append(
                        KeepTogether(
                            [
                                Spacer(1, 4),
                                *notas,
                                imagen,
                                _p(leyenda, estilos["center"]),
                            ]
                        )
                    )
                else:
                    story.extend(notas)
                story.append(Spacer(1, 4))
        else:
            story.append(_p("2. Resultados de los ensayos procesados", estilos["h1"]))
            story.append(_p("No se procesaron ensayos en esta sesión.", estilos["normal"]))

        story.append(_p("3. Conclusiones automáticas descriptivas", estilos["h1"]))
        if procesados:
            for clave in procesados:
                story.append(
                    _p(f"• {_conclusion_automatica(clave, resultados[clave])}", estilos["normal"])
                )
        else:
            story.append(_p("No hay resultados para resumir.", estilos["normal"]))

        story.append(_p("4. Observaciones del profesional responsable", estilos["h1"]))
        if metadatos.observaciones.strip():
            for parrafo in metadatos.observaciones.splitlines():
                if parrafo.strip():
                    story.append(_p(parrafo.strip(), estilos["normal"]))
        else:
            story.append(
                _p(
                    "Espacio reservado para las observaciones, interpretación y recomendaciones "
                    "del ingeniero responsable. El software no genera estas observaciones.",
                    estilos["normal"],
                )
            )

        firma = [
            ["Elaborado por", "Revisado / aprobado por"],
            [metadatos.responsable or "________________", "________________"],
            ["", ""],
            ["Fecha: ____________________", "Firma y sello"],
        ]
        story.append(
            KeepTogether(
                [
                    Spacer(1, 8),
                    _tabla(
                        firma,
                        estilos,
                        anchos=[8.4 * cm, 8.4 * cm],
                        alturas=[None, None, 4 * cm, None],
                    ),
                ]
            )
        )

        story.append(_p("5. Limitaciones y alcance", estilos["h1"]))
        limitaciones = [
            "Los controles internos orientan la revisión de datos y cálculos. El contraste normativo requiere las ediciones adoptadas, los registros del laboratorio y la verificación del muestreo y los equipos.",
            "El informe resume los resultados de la sesión. Su interpretación para decisiones de diseño requiere revisión y firma profesional.",
        ]
        if metadatos.modo_demo:
            limitaciones.append(
                "Los datos sintéticos ilustran el uso del sistema y el formato del informe."
            )
        for texto in limitaciones:
            story.append(_p(f"• {texto}", estilos["normal"]))

        story.append(
            KeepTogether(
                [
                    _p("6. Trazabilidad", estilos["h1"]),
                    _tabla(
                        [["Hash SHA-256", hash_doc], ["Versión de software", version]],
                        estilos,
                        anchos=[4 * cm, 12.8 * cm],
                        encabezado=False,
                    ),
                    _p(
                        "Huella de los metadatos, resultados y datos de entrada registrados de los ensayos incluidos. "
                        "La versión, las figuras y el archivo PDF se registran fuera de la huella.",
                        estilos["small"],
                    ),
                ]
            )
        )

        doc.build(story, onFirstPage=pie_pagina, onLaterPages=pie_pagina)
    except GeoLabError:
        raise
    except Exception as exc:  # pragma: no cover - ReportLab
        raise GeoLabError(f"No fue posible generar el PDF: {exc}") from exc

    contenido = buffer.getvalue()
    if not contenido.startswith(b"%PDF"):
        raise GeoLabError("El generador no produjo un PDF válido.")
    return contenido


def nombre_informe(metadatos: MetadatosInforme) -> str:
    """Nombre de descarga único, sin rutas ni caracteres problemáticos."""
    base = (metadatos.proyecto or "geotecnico").strip()
    limpio = "".join(c if c.isalnum() or c in "-_ " else "_" for c in base)
    limpio = "_".join(limpio.split())[:60] or "geotecnico"
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"GeoLab_{limpio}_{marca}.pdf"
