# Pruebas y cobertura

## 1. Comando principal

```bash
python -m pytest --cov --cov-report=term-missing --cov-fail-under=90
```

Configuración en `pyproject.toml`:

- `testpaths = ["tests"]`, `pythonpath = ["."]`;
- `--strict-markers` y `--strict-config`;
- cobertura con ramas (`branch = true`) sobre `core/`;
- umbral mínimo 90 % (`--cov-fail-under=90`).

## 2. Resultado real de la revisión

Ejecución local en Windows, Python 3.14.10, el 2026-12-13:

```text
270 passed in 6.56s
Required test coverage of 90% reached. Total coverage: 93.26%
```

Desglose:

| Suite | Pruebas | Resultado |
|-------|---------|-----------|
| `tests/unit` | 217 | 217 aprobadas |
| `tests/integration` | 53 | 53 aprobadas |
| **Total** | **270** | **270 aprobadas, 0 fallidas** |

No se omitieron pruebas ni se usaron `skip` para alcanzar el umbral.

## 3. Cobertura por módulo

Cobertura de ramas sobre `core/`:

| Módulo | Cobertura |
|--------|-----------|
| `core/atterberg.py` | 96 % |
| `core/cbr.py` | 90 % |
| `core/clasificacion.py` | 96 % |
| `core/compresion.py` | 93 % |
| `core/consolidacion.py` | 89 % |
| `core/corte_directo.py` | 94 % |
| `core/densidad_campo.py` | 97 % |
| `core/granulometria.py` | 92 % |
| `core/proctor.py` | 89 % |
| `core/gravedad_especifica.py` | 100 % |
| `core/humedad.py` | 100 % |
| **Total** | **93.26 %** |

`core/consolidacion.py` y `core/proctor.py` quedan por debajo del 90 % individual, pero
el total supera el umbral. Las líneas no cubiertas son, en su mayoría, ramas de error
defensivas y mensajes de validación; no se añadieron pruebas artificiales solo para
subir el número.

La cobertura se mide sobre el motor, no sobre la interfaz. Incluir `ui/` inflaría la
métrica con código de presentación y no demostraría corrección de fórmulas.

## 4. Qué cubren las pruebas unitarias

Cada ensayo tiene pruebas con valores calculados de forma independiente y casos límite:

- **Humedad:** fórmula directa, promedio, desviación poblacional, masas inconsistentes,
  un solo espécimen, dispersión.
- **Granulometría:** porcentajes retenidos/acumulados/pasantes, fracciones, tamices de
  referencia, interpolación semilogarítmica, no extrapolación, duplicados, masas
  negativas, suma mayor que el total.
- **Atterberg:** recta de fluidez conocida, mínimo de puntos, golpes duplicados o no
  positivos, R² bajo, LP y IP, rechazo de IP negativa.
- **Clasificación:** SUCS fino/grueso, CL-ML, GW/GP/SW/SP, GC/GM/SC/SM, símbolos
  duales, orgánicos indeterminados, AASHTO A-1 a A-7, índice de grupo, datos faltantes.
- **Gs:** cálculo a mano, tabla e interpolación del agua, temperaturas fuera de rango,
  denominador no positivo, rango físicamente válido.
- **Proctor:** MDD/OMC/R², densidades secas y ZAV, parábola invertida, vértice fuera de
  rango, puntos sobre la ZAV, humedades duplicadas.
- **CBR:** curva lineal, corrección de origen, adopción de 0.2", cobertura de 0.1"/0.2",
  monotonía, cargas negativas, moldes múltiples, estimación 95 % MDD y no extrapolación.
- **Corte directo:** envolvente conocida, áreas individuales, cohesión negativa no
  recortada, pendiente negativa, mínimo de especímenes, σ duplicados, R² bajo.
- **Compresión:** qu/cu/ε, área corregida, falta de caída, ε ≥ 100 %, deformaciones
  decrecientes, cargas nulas o negativas, tabla de consistencia.
- **Consolidación:** Cc/Cs y relaciones de vacíos, ausencia de descarga, un solo punto
  de descarga, Cs > Cc, dos puntos de carga, fases inválidas, monotonía, longitudes.
- **Densidad de campo:** volumen y densidades a mano, compactación relativa, sin MDD,
  masas inconsistentes, densidad fuera de rango, humedad inválida.
- **Validaciones:** jerarquía de excepciones, coma decimal, NaN/infinito, booleanos,
  rangos, longitudes, límite de filas, suma de porcentajes, normalización de texto.

Las pruebas de los defectos auditados funcionan como **regresión**: si se reintroduce
una extrapolación, un `Cc/5`, un recorte de cohesión o un grupo AASHTO por defecto, la
suite falla.

## 5. Pruebas de integración

### 5.1 PDF (`tests/integration/test_informe_pdf.py`, 9 pruebas)

- PDF válido con firma `%PDF` y texto esperado.
- Lista de ensayos pendientes.
- Informe sin resultados que no falla.
- Texto de usuario escapado y conservado literal.
- Figura corrupta omitida sin romper el documento.
- Figura válida incorporada.
- Hash documental sensible a los datos.
- Nombre de archivo único y seguro.
- Metadatos Unicode legibles.

Se usa `pypdf` para extraer y normalizar el texto, porque las etiquetas de tabla pueden
partirse en varias líneas.

### 5.2 Estado de sesión (`test_estado_sesion.py`, 17 pruebas)

- Inicialización de claves.
- Procedencia y figura al guardar.
- Invalidación de clasificaciones al cambiar granulometría o límites.
- Invalidación del informe al guardar un resultado.
- Exclusividad demostración/real y aumento de generación.
- Descarte de resultados de otro modo.
- Firmas estables y sensibles.
- Reinicio y claves de widget.

### 5.3 Gráficas (`test_graficas.py`, 12 pruebas)

Cada función devuelve un PNG real (cabecera PNG, tamaño > 0). Se comprueba que no se
grafique con datos insuficientes y que no queden figuras abiertas por el flujo normal.

### 5.4 Aplicación Streamlit (`test_app_streamlit.py`, 15 pruebas)

Con `streamlit.testing.v1.AppTest`:

- carga de la página de inicio sin excepciones;
- carga de cada una de las 13 páginas;
- activación del modo demostración sin excepciones.

AppTest se ejecuta contra `Path(__file__).resolve().parents[2] / "app.py"` y navega
estableciendo `session_state["pagina_actual"]` antes de `run()`. No se depende de
selectores CSS internos.

## 6. Pruebas que no se hicieron

- No hay pruebas de carga con múltiples usuarios concurrentes.
- No hay pruebas de navegador real (Playwright/Selenium); AppTest no valida píxeles ni
  CSS.
- No hay comparación contra un laboratorio certificado ni contra muestras físicas.
- No se ejecutó el workflow de GitHub Actions en esta revisión; se ejecutaron localmente
  los mismos comandos. No se afirma un resultado de CI que no se haya observado.
- No se prueba la calidad tipográfica del PDF más allá de la extracción de texto.

## 7. Reproducibilidad

```bash
python -m venv venv
# Windows: .\venv\Scripts\Activate.ps1
# Linux/macOS: source venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest --cov --cov-report=term-missing --cov-fail-under=90
```

Las versiones de Python y de dependencias están fijadas o acotadas en
`pyproject.toml` y `requirements*.txt`. Los resultados pueden variar ligeramente en
otros sistemas operativos o versiones de Python; el umbral de cobertura y las pruebas
deben volver a ejecutarse.
