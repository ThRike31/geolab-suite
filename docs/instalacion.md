# Instalación, ejecución y CI

## 1. Requisitos

- Python **3.11 o superior**. La revisión local se hizo con **3.14.10**; el workflow de
  CI usa **3.13**.
- Windows, Linux o macOS.
- No requiere base de datos, servidor de aplicaciones ni servicios externos.
- No se usa SciPy; la interpolación y los ajustes se resuelven con NumPy.

Dependencias de producción (fijadas):

```text
streamlit==1.67.0
numpy==2.5.5
pandas==3.1.1
matplotlib==3.11.2
reportlab==5.1.0
pillow==13.0.0
```

Dependencias de desarrollo:

```text
pytest==9.2.0
pytest-cov==7.1.0
pypdf==7.3.1
ruff==0.17.7
bandit==1.9.4
pip-audit==2.10.1
```

`pypdf` solo se usa en las pruebas para extraer el texto del PDF generado.

## 2. Instalación en Windows (PowerShell)

```powershell
cd "C:\ruta\al\Proyecto 01"
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Si PowerShell bloquea la activación del entorno:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

Alternativa sin activar el entorno:

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m streamlit run app.py
```

## 3. Instalación en Linux / macOS

```bash
cd /ruta/al/Proyecto\ 01
python3 -m venv venv
source venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

En Debian/Ubuntu puede ser necesario instalar primero:

```bash
sudo apt update
sudo apt install python3-venv python3-pip
```

## 4. Ejecución

```bash
python -m streamlit run app.py
```

La aplicación queda disponible en `http://localhost:8501`. Para detenerla, `Ctrl+C`.

Opciones útiles:

```bash
python -m streamlit run app.py --server.port 8502
python -m streamlit run app.py --server.address 127.0.0.1
```

La configuración de `.streamlit/config.toml` ya define tema claro, `headless = true`,
`enableXsrfProtection = true`, `enableCORS = true` y telemetría desactivada. Si publica
la aplicación en red, hágalo detrás de un proxy con TLS y autenticación (ver
[`seguridad.md`](seguridad.md)).

## 5. Instalación para desarrollo

```bash
pip install -r requirements-dev.txt
```

Verificación completa:

```bash
python -m pytest --cov --cov-report=term-missing --cov-fail-under=90
ruff check .
ruff format --check .
bandit -q -c pyproject.toml -r core services ui utils app.py
pip-audit -r requirements.txt
```

Medición de rendimiento opcional:

```bash
python scripts/benchmark.py
```

## 6. Integración continua

`.github/workflows/ci.yml` se ejecuta en `ubuntu-latest` y `windows-latest` con Python
3.13 ante `push` a `main` o `refactor/auditoria-v3`, en cada `pull_request` y de forma
manual (`workflow_dispatch`). Pasos:

1. Instalación de `requirements-dev.txt`.
2. `ruff check .` y `ruff format --check .`.
3. Bandit sobre `core services ui utils app.py`.
4. `pip-audit -r requirements.txt`.
5. `pytest` con cobertura XML y umbral 90 %.
6. Publicación del artefacto `cobertura-core` en Ubuntu.

El workflow tiene `permissions: contents: read` y `concurrency` para cancelar
ejecuciones anteriores de la misma referencia. No se ha ejecutado en GitHub durante
esta revisión; solo se ejecutaron localmente los mismos comandos.

## 7. Solución de problemas

| Síntoma | Causa probable | Acción |
|---------|----------------|--------|
| `streamlit: command not found` | Entorno virtual inactivo o dependencias no instaladas | Active `venv` o use `python -m streamlit` |
| El puerto 8501 está ocupado | Otra instancia o proceso | `--server.port 8502` |
| Error al activar `Activate.ps1` | Política de ejecución de PowerShell | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` |
| `ModuleNotFoundError: core` | Se ejecutó desde otro directorio | Ejecute desde la raíz del proyecto o use `python -m streamlit run app.py` |
| Faltan acentos o símbolos en el PDF | DejaVuSans no disponible | Instale la fuente o acepte el respaldo Helvetica (el PDF sigue siendo válido) |
| `pip-audit --strict` falla | La herramienta no puede actualizar `pip` en su entorno aislado | Use `pip-audit -r requirements.txt` sin `--strict` |
| Las pruebas de Streamlit fallan por rutas | Directorio de trabajo distinto | Ejecute `pytest` desde la raíz; las pruebas resuelven `app.py` con `Path(__file__)` |

## 8. Docker

No se incluye Dockerfile. Para este alcance (una app Streamlit sin servicios externos)
no aporta una ventaja verificable frente a un entorno virtual, y un contenedor mal
configurado añadiría superficie de red. Si se requiere, debe construirse como usuario
no root, con las dependencias fijadas, `--server.address 0.0.0.0` solo detrás de proxy
y sin incluir datos reales en la imagen.

## 9. Desinstalación / limpieza

- Detenga la aplicación con `Ctrl+C`.
- Desactive el entorno con `deactivate`.
- La aplicación no escribe archivos de resultados ni PDFs en disco; el informe se
  genera en memoria. Borrar la carpeta del proyecto elimina todo lo persistente.
