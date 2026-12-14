"""Datos ficticios para el modo demostración.

Ningún valor de este módulo debe interpretarse como dato experimental real.
Se usan únicamente para explorar la aplicación y el formato del informe.
"""

from __future__ import annotations

import pandas as pd


def humedad() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Espécimen": ["C-1", "C-2", "C-3"],
            "Masa recipiente (g)": [22.10, 21.85, 23.04],
            "Recipiente + suelo húmedo (g)": [102.40, 98.70, 111.25],
            "Recipiente + suelo seco (g)": [88.20, 85.10, 95.60],
        }
    )


def granulometria() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Tamiz": [
                '3/4"',
                '3/8"',
                "N° 4",
                "N° 10",
                "N° 20",
                "N° 40",
                "N° 60",
                "N° 100",
                "N° 200",
            ],
            "Abertura (mm)": [19.0, 9.5, 4.75, 2.0, 0.85, 0.425, 0.25, 0.15, 0.075],
            "Peso retenido (g)": [0.0, 30.0, 70.0, 100.0, 60.0, 90.0, 80.0, 120.0, 150.0],
        }
    )


def limite_liquido() -> pd.DataFrame:
    return pd.DataFrame({"Golpes (N)": [18, 25, 32], "Humedad (%)": [32.1, 30.0, 28.2]})


def limite_plastico() -> pd.DataFrame:
    return pd.DataFrame({"Determinación": ["LP-1", "LP-2"], "Límite plástico (%)": [17.5, 18.0]})


def gravedad_especifica() -> dict[str, float]:
    return {
        "masa_suelo_seco": 50.0,
        "masa_picnometro_agua": 645.20,
        "masa_picnometro_agua_suelo": 676.80,
        "temperatura": 20.0,
    }


def proctor() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Humedad w (%)": [8.0, 10.5, 12.8, 15.2, 17.5],
            "Densidad húmeda (g/cm³)": [1.72, 1.85, 1.95, 1.92, 1.84],
        }
    )


def cbr(golpes: int) -> pd.DataFrame:
    penetraciones = [0.025, 0.050, 0.075, 0.100, 0.150, 0.200, 0.300, 0.400, 0.500]
    cargas = {
        56: [45, 120, 230, 350, 520, 670, 880, 1020, 1120],
        25: [30, 80, 155, 240, 365, 480, 640, 760, 850],
        10: [15, 45, 90, 145, 225, 300, 410, 500, 570],
    }
    return pd.DataFrame({"Penetración (pulg)": penetraciones, "Carga (lb)": cargas[golpes]})


def corte_directo() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Espécimen": ["E-1", "E-2", "E-3"],
            "Esfuerzo normal σn (kg/cm²)": [0.5, 1.0, 2.0],
            "Fuerza cortante máxima (kg)": [12.5, 21.8, 38.6],
        }
    )


def compresion() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Deformación Δ (mm)": [0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0],
            "Carga P (kg)": [
                0,
                2.5,
                5.8,
                10.2,
                15.1,
                19.8,
                23.5,
                25.2,
                25.0,
                24.8,
                24.3,
                22.0,
                18.5,
            ],
        }
    )


def consolidacion() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Presión σ (kg/cm²)": [0.125, 0.25, 0.50, 1.0, 2.0, 4.0, 8.0, 4.0, 1.0, 0.25],
            "Deformación Δh (mm)": [0.05, 0.12, 0.28, 0.55, 1.05, 1.80, 2.85, 2.70, 2.35, 2.05],
            "Fase": ["Carga"] * 7 + ["Descarga"] * 3,
        }
    )


def densidad_campo() -> dict[str, object]:
    return {
        "ubicacion": "Calicata C-1, 0.00–0.30 m",
        "masa_inicial": 6500.0,
        "masa_final": 3200.0,
        "masa_cono": 720.0,
        "densidad_arena": 1.42,
        "masa_suelo": 3850.0,
        "humedad": 12.5,
        "mdd": 1.85,
    }


def clasificacion() -> dict[str, float]:
    return {
        "grava": 10.0,
        "arena": 60.0,
        "finos": 30.0,
        "ll": 30.0,
        "ip": 12.25,
        "cu": 8.0,
        "cc": 2.1,
    }


def metadatos_informe() -> dict[str, str]:
    return {
        "proyecto": "Estudio geotécnico de demostración — GeoLab Suite",
        "solicitante": "Cliente de demostración",
        "ubicacion": "Tramo de ejemplo, 0+000 a 1+000",
        "responsable": "Ingeniero de demostración",
        "muestra": "M-1",
        "calicata": "C-1",
        "profundidad": "0.00–1.50 m",
        "fecha_ensayo": "Fecha ficticia",
        "observaciones": "Datos de demostración. Reemplace este texto por las observaciones del profesional responsable.",
    }
