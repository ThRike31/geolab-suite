# GeoLab Suite v3.0

Aplicación de escritorio/servidor local para procesar ensayos de mecánica de suelos,
validar los datos, conservar la trazabilidad de cada cálculo y generar un informe PDF
en memoria. La versión 3.0 es una refactorización auditable del prototipo original:
se separó el motor de cálculo de Streamlit, se corrigieron errores de cálculo y se
reforzaron la validación, la seguridad y las pruebas.

> **Estado:** proyecto académico. No sustituye el criterio de un ingeniero competente
> ni reemplaza los procedimientos normativos completos de laboratorio.

---

## 1. Inicio rápido

### Requisitos

- Python **3.11 o superior** (probado localmente con 3.14.10; CI configurada con 3.13).
- Windows, Linux o macOS. No requiere base de datos ni servicios externos.
- No se usa SciPy: la interpolación y los ajustes se resuelven con NumPy.

### Instalación y ejecución

**Windows (PowerShell)**

```powershell
cd "C:\ruta\al\proyecto"
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m streamlit run app.py
```

**Linux / macOS**

```bash
cd /ruta/al/proyecto
python3 -m venv venv
source venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m streamlit run app.py
```

La aplicación queda disponible en `http://localhost:8501`. Para detenerla, `Ctrl+C`.

### Instalación para desarrollo

```bash
pip install -r requirements-dev.txt
```

`requirements-dev.txt` incluye pruebas, cobertura, Ruff, Bandit y pip-audit, además de
`pypdf` para verificar el contenido del PDF generado.

---

## 2. Verificación

```bash
# Pruebas + cobertura del motor de cálculo (falla si baja de 90 %)
python -m pytest --cov --cov-report=term-missing --cov-fail-under=90

# Estilo y formato
ruff check .
ruff format --check .

# Seguridad estática y auditoría de dependencias
bandit -q -c pyproject.toml -r core services ui utils app.py
pip-audit -r requirements.txt

# Medición reproducible de rendimiento (opcional)
python scripts/benchmark.py
```

Resultados reales de esta revisión (Windows, Python 3.14.10):

- **270 pruebas aprobadas** (217 unitarias, 53 de integración), 0 fallidas.
- **93.26 %** de cobertura de ramas sobre `core/` (umbral exigido: 90 %).
- **Ruff**: `All checks passed!` y `69 files already formatted`.
- **Bandit**: sin hallazgos (`No issues identified`).
- **pip-audit**: `No known vulnerabilities found`.

Los detalles y la interpretación están en [`docs/pruebas.md`](docs/pruebas.md) y
[`docs/seguridad.md`](docs/seguridad.md). Las cifras no se extrapolan a otros equipos
ni a una ejecución de CI que aún no se haya realizado.

---

## 3. Módulos disponibles

| N.º | Módulo | Referencia principal | Unidades de salida |
|----|--------|----------------------|--------------------|
| 1 | Contenido de humedad | ASTM D2216 / NTP 339.127 | % |
| 2 | Granulometría por tamizado | ASTM D6913 / NTP 339.128 | % que pasa, mm |
| 3 | Límites de consistencia | ASTM D4318 / NTP 339.129 | % |
| 4 | Clasificación SUCS / AASHTO | ASTM D2487; AASHTO M 145 / ASTM D3282 | símbolo, IG |
| 5 | Gravedad específica de sólidos | ASTM D854 / NTP 339.131 | adimensional |
| 6 | Compactación Proctor | ASTM D698 / D1557; NTP 339.141 / 339.142 | g/cm³, % |
| 7 | CBR | ASTM D1883 / NTP 339.145 | % |
| 8 | Corte directo | ASTM D3080 / NTP 339.171 | kg/cm², grados |
| 9 | Compresión no confinada | ASTM D2166 / NTP 339.167 | kg/cm², % |
| 10 | Consolidación unidimensional | ASTM D2435 / NTP 339.154 | adimensional |
| 11 | Densidad de campo (cono de arena) | ASTM D1556 / NTP 339.143 | g/cm³, % |
| 12 | Informe PDF | — | documento A4 |

La interfaz mantiene las unidades visibles, mensajes de validación contextuales y el
estado de cada ensayo (procesado, pendiente o invalidado por cambio de datos).

---

## 4. Arquitectura

```text
app.py                      Router delgado de Streamlit
core/                       Motor de cálculo puro (sin Streamlit)
  humedad.py, granulometria.py, atterberg.py, clasificacion.py,
  gravedad_especifica.py, proctor.py, cbr.py, corte_directo.py,
  compresion.py, consolidacion.py, densidad_campo.py
services/
  graficas.py               Figuras Matplotlib → PNG en memoria
  reportes.py               Informe ReportLab en BytesIO, escapado y con hash
ui/
  state.py                  Estado de sesión, firmas e invalidación
  theme.py, componentes.py  Identidad visual y componentes accesibles
  demo.py                   Datos ficticios, solo en modo demostración
  pages/                    Una página por ensayo
utils/
  validaciones.py           Conversión, rangos y límites defensivos
  excepciones.py            Errores de negocio específicos
tests/
  unit/                     Cálculo y validación, valores verificables
  integration/              PDF, gráficas, estado y AppTest de Streamlit
scripts/benchmark.py        Banco de medición reproducible
.github/workflows/ci.yml    Lint, seguridad, auditoría y pruebas
```

Reglas de dependencia:

```text
ui/pages  →  ui/state, services, core, utils
services  →  core, utils
core      →  utils
utils     →  (biblioteca estándar y NumPy cuando corresponde)
```

`core/` no importa Streamlit ni ReportLab. Los resultados son dataclasses inmutables
con su estado de validez y advertencias. Esto permite probar el cálculo de forma
independiente y reutilizarlo en el informe.

---

## 5. Integridad de la sesión

- Los resultados se guardan por clave de ensayo con fecha, modo (demostración/real),
  firma de los datos de entrada y dependencias.
- Cambiar granulometría o límites invalida SUCS y AASHTO; cambiar cualquier ensayo
  invalida el PDF generado.
- Los modos demostración y real son **excluyentes**: al cambiarlos se borran
  resultados, figuras e informe, y se incrementa la generación de widgets para no
  arrastrar valores del modo anterior.
- Un resultado cuya firma no coincide con los datos visibles se descarta; nunca se
  muestra un cálculo viejo como si correspondiera a los datos actuales.

---

## 6. Informe PDF

- Se construye íntegramente en un `io.BytesIO`; **no se escribe ningún archivo en el
  servidor** y no existe un nombre compartido tipo `Informe_Geotecnico_GeoLab.pdf`.
- Todo texto de usuario se escapa antes de llegar a `Paragraph`, evitando inyección de
  marcado XML y caídas del generador.
- Incluye portada, identificador único, hash SHA-256 del contenido, versión, estado de
  los 13 resultados (incluidos los pendientes), resultados, advertencias, figuras,
  conclusiones automáticas descriptivas y un espacio separado para las observaciones
  del profesional.
- Usa DejaVuSans cuando está disponible para conservar acentos y símbolos; si no,
  recurre a Helvetica con registro del aviso.
- El nombre de descarga se sanea y lleva marca temporal; no depende de rutas del
  servidor.

En modo demostración el PDF se marca explícitamente como **DATOS DE DEMOSTRACIÓN** y
no debe usarse para diseño.

---

## 7. Seguridad

Controles implementados:

- Validación estricta de números finitos, rangos, longitudes, duplicados y límites de
  filas (máximo 500) antes de calcular.
- Excepciones específicas (`ValidacionError`, `DatosInsuficientesError`,
  `CalculoInvalidoError`, `RecursoNoDisponibleError`) y mensajes de usuario sin trazas.
- HTML crudo limitado a CSS y banner constantes; la única etiqueta interpolada
  (`norma`) se escapa. No se interpola texto de usuario en `unsafe_allow_html`.
- PDF con escape de todo el texto y generación en memoria.
- `enableXsrfProtection` y `enableCORS` activos; telemetría de Streamlit desactivada.
- Dependencias fijadas y auditadas; secretos y artefactos excluidos por `.gitignore`.
- Sin envío de datos a servicios externos.

Riesgos residuales y recomendaciones en [`docs/seguridad.md`](docs/seguridad.md).

---

## 8. Pruebas y cobertura

Las pruebas unitarias cubren fórmulas y condiciones de rechazo con valores calculados
de forma independiente. Las de integración verifican el PDF real, las gráficas, el
estado de sesión y el arranque de cada página con `streamlit.testing.v1.AppTest`.

```text
270 passed in 6.56 s
Cobertura de ramas sobre core/: 93.26 %
```

Tabla por módulo en [`docs/pruebas.md`](docs/pruebas.md). La cobertura se mide sobre
`core/`; no se infla contando código de interfaz.

---

## 9. Limitaciones

- No implementa autenticación ni autorización; está pensado para uso local o para una
  red controlada. Si se publica, debe colocarse detrás de un proxy con TLS y control
  de acceso.
- Automatiza cálculos, no el procedimiento completo de laboratorio (calibración,
  muestreo, tiempos de saturación, correcciones específicas de equipo).
- SUCS no infiere OL/OH/Pt para suelos orgánicos: los marca como indeterminados.
- En consolidación, `Cc` se obtiene de los dos últimos puntos de carga (pendiente
  virgen simplificada) y `Cs` solo si hay al menos dos puntos de descarga válidos; no
  se inventa `Cc/5`.
- El CBR no se denomina “al 95 % de la MDD”; esa estimación solo se calcula por
  interpolación explícita entre moldes con densidad registrada y dentro del intervalo
  ensayado.
- La compactación relativa de campo se muestra como referencia; el umbral de 95 % no
  constituye aceptación automática.
- La fuente Unicode depende de que DejaVuSans esté disponible en el sistema o en
  Matplotlib; si falta, el PDF sigue siendo válido con Helvetica, pero puede perder
  algunos caracteres.
- El rendimiento se midió en un equipo concreto; no es una garantía para otros
  entornos.

---

## 10. Documentación

- [`docs/formulas.md`](docs/formulas.md): fórmulas, variables, unidades, condiciones y
  referencias normativas.
- [`docs/arquitectura.md`](docs/arquitectura.md): capas, estado, flujo de datos y
  decisiones de diseño.
- [`docs/auditoria.md`](docs/auditoria.md): hallazgos, correcciones y evidencia.
- [`docs/seguridad.md`](docs/seguridad.md): modelo de amenazas, controles, resultados
  reales de Bandit/pip-audit y riesgos residuales.
- [`docs/pruebas.md`](docs/pruebas.md): estrategia, resultados y cobertura.
- [`docs/rendimiento.md`](docs/rendimiento.md): método y mediciones locales.
- [`docs/instalacion.md`](docs/instalacion.md): instalación detallada, CI y solución de
  problemas.

---

## 11. Contribución

1. Cree una rama desde `refactor/auditoria-v3`.
2. Mantenga `core/` libre de Streamlit.
3. Añada o actualice pruebas para cualquier cambio de cálculo.
4. Ejecute `ruff check .`, `ruff format --check .`, `bandit` y `pytest`.
5. No incluya PDFs, capturas, datos reales de clientes ni secretos.
6. Documente el cambio de fórmula o de criterio normativo en `docs/formulas.md`.

No se publica ni se empuja nada sin autorización expresa.

---

## 12. Licencia

Proyecto académico de uso educativo. Las referencias normativas pertenecen a sus
respectivos organismos; este repositorio no reproduce sus textos completos.
