"""Configuración común de las pruebas.

Se fuerza el backend no interactivo de Matplotlib para que las gráficas puedan
generarse en CI sin servidor X y sin abrir ventanas.
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
