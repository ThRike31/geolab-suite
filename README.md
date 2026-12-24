# GeoLab Suite v3.0

GeoLab Suite es una aplicación web en Python y Streamlit para registrar, procesar y
documentar ensayos de mecánica de suelos. Se desarrolló para el Trabajo de Investigación
Formativa del curso de Mecánica de Suelos de la Facultad de Ingeniería Civil de la
Universidad Nacional Santiago Antúnez de Mayolo (FIC-UNASAM).

## Alcance académico

| Módulo | Funcionalidad |
| --- | --- |
| Contenido de humedad | Cálculo gravimétrico por espécimen a partir de pesadas. |
| Granulometría por tamizado | Captura por formatos de laboratorio o nominal ASTM E11, con y sin lavado, balance de masas y curva semilogarítmica. |
| Límites de Atterberg | LL, LP e IP, curva de fluidez e ingreso de pesadas o humedades. |
| Gravedad específica de sólidos | Cálculo por picnómetro y corrección a 20 °C con la temperatura registrada. |
| Clasificación de suelos | SUCS y AASHTO con procedencia de parámetros y controles de transferencia. |
| Informe técnico | PDF con entradas, resultados, figuras, advertencias, firmas y huella SHA-256 de los metadatos y datos de los ensayos incluidos. |

El perfil académico es el predeterminado. El código de los módulos de Proctor, CBR,
corte directo, compresión no confinada, consolidación y densidad de campo se conserva
en el repositorio.

## Ejecutar en local

Se recomienda **Python 3.14**, verificado en Windows con **3.14.10**. Los paquetes de
ejecución están fijados en `requirements.txt` y requieren Python 3.12 o superior.

Desde la raíz del repositorio, en Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

En Linux o macOS:

```bash
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

Abra [http://localhost:8501](http://localhost:8501). Para empezar con los formularios
vacíos, conserve el modo real y registre un código de muestra en la barra lateral.
Ingrese las observaciones experimentales, calcule los ensayos, revise los insumos de
clasificación y descargue el PDF desde **Informe PDF**.

**Modo demostración** carga datos sintéticos y los identifica en la aplicación y el PDF.
Cambiar de modo o registrar otra muestra reinicia la captura de la sesión. Descargue
el informe antes de iniciar otra captura.

## Desplegar en Streamlit Community Cloud

Después de publicar el repositorio en GitHub, inicie sesión en
[Streamlit Community Cloud](https://share.streamlit.io) y seleccione **Create app**.
Indique el repositorio, la rama publicada y `app.py` como archivo principal.
Elija **Python 3.14** en **Advanced settings** y pulse **Deploy**. La aplicación usa
`requirements.txt` en la raíz y funciona sin secretos de despliegue.
[Guía oficial de despliegue](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

## Pruebas

```bash
python -m pip install -r requirements-dev.txt
python -m pytest --cov --cov-report=term --cov-fail-under=90
ruff check .
ruff format --check .
```

Verificación de esta versión en Windows con Python 3.14.10: **348 de 348 pruebas
aprobadas**, 0 fallidas, 0 omitidas y **94,44 % de cobertura** del motor `core/`,
con medición de ramas habilitada. Ruff aprobó análisis y formato. El flujo de CI
está configurado para Python 3.14 en Linux y Windows.

## Limitaciones

- La aplicación procesa las lecturas ingresadas. La preparación de muestras, la
  calibración y la interpretación profesional se verifican por separado.
- El balance de masas abierto bloquea la clasificación. Las fracciones granulométricas
  permanecen disponibles como resultados provisionales.
- El formato de laboratorio permite usar el pasante medido del N.º 200 a 0,074 mm como
  criterio de compatibilidad, identificado en la procedencia del informe. La serie
  ASTM usa 0,075 mm como referencia nominal. La equivalencia normativa entre cortes
  queda sin verificar.
- Los diámetros efectivos requieren un intervalo experimental que acote el porcentaje
  objetivo. La clasificación puede quedar indeterminada por datos insuficientes.
- El estado vive en la sesión de Streamlit. El informe se genera en memoria y el
  programa carece de cuentas de usuario y almacenamiento persistente.

El cálculo reside en `core/`, las gráficas y reportes en `services/` y la interfaz
en `ui/`. Consulte las [fórmulas y referencias](docs/formulas.md) y la
[arquitectura](docs/arquitectura.md) para más detalle.
