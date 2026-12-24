"""Pruebas de integración del informe PDF en memoria.

Se verifica el contrato público: PDF válido, texto escapado, ensayos pendientes
visibles, nombre de archivo único y tolerancia a figuras corruptas.
"""

from __future__ import annotations

import io
import math

import pytest
from pypdf import PdfReader

from core.atterberg import calcular_limite_liquido, calcular_limite_plastico
from core.cbr import calcular_molde_cbr
from core.clasificacion import clasificar_aashto, clasificar_sucs
from core.compresion import calcular_compresion
from core.consolidacion import calcular_consolidacion
from core.corte_directo import calcular_corte_directo
from core.densidad_campo import calcular_densidad_campo
from core.granulometria import calcular_granulometria
from core.gravedad_especifica import calcular_gravedad_especifica
from core.humedad import calcular_humedad
from core.proctor import calcular_proctor
from services.reportes import MetadatosInforme, generar_informe_pdf, nombre_informe

pytestmark = pytest.mark.integration


def _resultados_completos() -> dict[str, object]:
    """Un resultado representativo de cada ensayo, con datos autónomos."""
    humedad = calcular_humedad(
        [
            {"id": "M-1", "mc": 20.0, "mcms": 120.0, "mcds": 100.0},
            {"id": "M-2", "mc": 20.0, "mcms": 123.0, "mcds": 102.4},
        ]
    )
    granulometria = calcular_granulometria(
        1000.0,
        [
            ('3/8"', 9.5, 100.0),
            ("N° 4", 4.75, 100.0),
            ("N° 40", 0.425, 200.0),
            ("N° 200", 0.075, 300.0),
        ],
    )
    ll = calcular_limite_liquido([(10, 48.2), (20, 44.9), (30, 42.7), (40, 41.0)])
    lp = calcular_limite_plastico([22.0, 22.6, 23.1])
    sucs = clasificar_sucs(10.0, 20.0, 70.0, ll.limite_liquido_pct, lp.limite_plastico_pct)
    aashto = clasificar_aashto(30.0, 60.0, 90.0, ll.limite_liquido_pct, lp.limite_plastico_pct)
    gs = calcular_gravedad_especifica(50.0, 650.0, 681.0, 20.0)
    proctor = calcular_proctor(
        [8.0, 11.0, 14.0, 17.0, 20.0],
        [g * 1.1 for g in (1.62, 1.755, 1.80, 1.755, 1.62)],
        gravedad_especifica=2.65,
    )
    cbr = calcular_molde_cbr(
        [0.0, 0.05, 0.10, 0.15, 0.20, 0.30],
        [0.0, 100.0, 200.0, 300.0, 400.0, 600.0],
        golpes=56,
        densidad_seca_g_cm3=1.85,
    )
    corte = calcular_corte_directo(
        [0.5, 1.0, 1.5, 2.0],
        [t * 100.0 for t in (0.49, 0.78, 1.07, 1.35)],
        area_cm2=100.0,
    )
    diametro = 2.0 * math.sqrt(100.0 / math.pi)
    compresion = calcular_compresion(
        diametro,
        10.0,
        [0.0, 5.0, 10.0, 15.0],
        [0.0, 120.0, 260.0, 180.0],
    )
    consolidacion = calcular_consolidacion(
        20.0,
        1.0,
        [0.5, 1.0, 2.0, 1.0, 0.5],
        [2.0, 4.0, 6.0, 5.5, 5.0],
        ["Carga", "Carga", "Carga", "Descarga", "Descarga"],
    )
    densidad = calcular_densidad_campo(
        masa_inicial_frasco_arena_g=6500.0,
        masa_final_frasco_arena_g=3200.0,
        masa_arena_cono_g=720.0,
        densidad_arena_g_cm3=1.42,
        masa_suelo_humedo_g=3850.0,
        humedad_pct=12.5,
        mdd_g_cm3=1.85,
    )
    return {
        "humedad": humedad,
        "granulometria": granulometria,
        "limite_liquido": ll,
        "limite_plastico": lp,
        "sucs": sucs,
        "aashto": aashto,
        "gravedad_especifica": gs,
        "proctor": proctor,
        "cbr": cbr,
        "corte_directo": corte,
        "compresion": compresion,
        "consolidacion": consolidacion,
        "densidad_campo": densidad,
    }


def _texto(pdf: bytes) -> str:
    lector = PdfReader(io.BytesIO(pdf))
    crudo = "\n".join(pagina.extract_text() or "" for pagina in lector.pages)
    # El texto extraído inserta saltos de línea donde el PDF ajusta la tabla.
    return " ".join(crudo.split())


@pytest.fixture(scope="module")
def metadatos() -> MetadatosInforme:
    return MetadatosInforme(
        proyecto="Estudio geotécnico de referencia",
        solicitante="Cliente de prueba",
        ubicacion="Lima, Perú",
        responsable="Ing. Responsable",
        muestra="M-1",
        calicata="C-1",
        profundidad="1.50 m",
        fecha_ensayo="2026-12-13",
        observaciones="Observación profesional registrada manualmente.",
    )


def test_pdf_valido_y_texto_esperado(metadatos: MetadatosInforme) -> None:
    pdf = generar_informe_pdf(metadatos, _resultados_completos())
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 10_000
    texto = _texto(pdf)
    assert "GeoLab Suite" in texto
    assert "Estudio geotécnico de referencia" in texto
    assert "Procesado" in texto
    assert "Pendiente / no registrado" not in texto  # todos los ensayos procesados
    assert "Conclusiones automáticas descriptivas" in texto
    assert "Gravedad específica de sólidos (Gs)" in texto
    assert "La gravedad específica de sólidos corregida a 20 °C es" in texto
    assert "Observaciones del profesional responsable" in texto
    assert "Observación profesional registrada manualmente." in texto


def test_pdf_lista_ensayos_pendientes(metadatos: MetadatosInforme) -> None:
    resultados = {"humedad": _resultados_completos()["humedad"]}
    texto = _texto(generar_informe_pdf(metadatos, resultados))
    assert "Pendiente / no registrado" in texto
    assert "Compactación Proctor" in texto
    assert "Ensayo CBR" in texto


def test_pdf_sin_resultados_no_falla(metadatos: MetadatosInforme) -> None:
    pdf = generar_informe_pdf(metadatos, {})
    assert pdf.startswith(b"%PDF")
    texto = _texto(pdf)
    assert "No se procesaron ensayos en esta sesión." in texto


def test_texto_del_usuario_se_escapa_y_se_conserva_literal() -> None:
    malicioso = "<script>alert('x')</script> & <b>negrita</b>"
    metadatos = MetadatosInforme(
        proyecto=malicioso,
        solicitante="A & B",
        observaciones=f"Observación con marcado: {malicioso}",
    )
    texto = _texto(generar_informe_pdf(metadatos, {"humedad": _resultados_completos()["humedad"]}))
    # El texto debe aparecer literal (escapado en el marcado interno) y no
    # interpretarse como etiquetas que desaparezcan del documento.
    assert "<script>alert('x')</script>" in texto
    assert "<b>negrita</b>" in texto
    assert "A & B" in texto


def test_figura_corrupta_se_omite_sin_romper_el_pdf(metadatos: MetadatosInforme) -> None:
    pdf = generar_informe_pdf(
        metadatos,
        {"humedad": _resultados_completos()["humedad"]},
        figuras={"humedad": b"esto no es un PNG"},
    )
    assert pdf.startswith(b"%PDF")


def test_figura_valida_se_incorpora(metadatos: MetadatosInforme) -> None:
    from services.graficas import grafica_granulometria

    resultados = _resultados_completos()
    png = grafica_granulometria(resultados["granulometria"])
    assert png is not None
    pdf = generar_informe_pdf(metadatos, resultados, figuras={"granulometria": png})
    assert pdf.startswith(b"%PDF")
    assert "/Image" in pdf.decode("latin-1", errors="ignore")


def test_hash_documental_cambia_con_los_datos(metadatos: MetadatosInforme) -> None:
    import re

    pdf_1 = generar_informe_pdf(metadatos, {"humedad": _resultados_completos()["humedad"]})
    otros = MetadatosInforme(proyecto=metadatos.proyecto, solicitante="Otro solicitante")
    pdf_2 = generar_informe_pdf(otros, {"humedad": _resultados_completos()["humedad"]})
    patron = r"Hash SHA-256\s+([a-f0-9]{64})"
    texto_1, texto_2 = _texto(pdf_1), _texto(pdf_2)
    assert re.search(patron, texto_1)[1] != re.search(patron, texto_2)[1]
    assert "Hash SHA-256" not in PdfReader(io.BytesIO(pdf_1)).pages[0].extract_text()
    assert "6. Trazabilidad" in texto_1 and "Versión de software 3.0" in texto_1


def test_nombre_de_informe_es_unico_y_seguro(metadatos: MetadatosInforme) -> None:
    nombre = nombre_informe(metadatos)
    assert nombre.startswith("GeoLab_")
    assert nombre.endswith(".pdf")
    assert "/" not in nombre and "\\" not in nombre
    assert ".." not in nombre
    assert " " not in nombre

    raro = MetadatosInforme(proyecto="../../etc/passwd")
    nombre_raro = nombre_informe(raro)
    assert "/" not in nombre_raro
    assert ".." not in nombre_raro
    assert nombre_raro.endswith(".pdf")


def test_metadatos_unicode_generan_pdf_legible() -> None:
    metadatos = MetadatosInforme(
        proyecto="Carretera Cañete–Yauyos",
        ubicacion="Ñuñoa",
        responsable="Ing. Muñoz",
        observaciones="Suelo limo-arcilloso con grava.",
    )
    texto = _texto(generar_informe_pdf(metadatos, {"humedad": _resultados_completos()["humedad"]}))
    assert "Cañete–Yauyos" in texto
    assert "Ñuñoa" in texto
