"""Selección del perfil de uso en el despliegue."""

from os import getenv


def perfil_academico() -> bool:
    return getenv("GEOLAB_PERFIL", "").strip().lower() != "completo"
