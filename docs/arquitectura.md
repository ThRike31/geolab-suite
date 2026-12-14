# Arquitectura

## 1. Objetivo

Separar el cálculo geotécnico de la interfaz para que:

- las fórmulas se puedan probar sin Streamlit;
- los resultados conserven validez, advertencias y trazabilidad;
- las gráficas y el PDF se generen una sola vez por cálculo y se reutilicen;
- ningún dato de una muestra se mezcle con otra ni con el modo demostración.

## 2. Capas

```text
┌──────────────────────────────────────────────────────────────┐
│ ui/ (Streamlit)                                              │
│  app.py → ui/pages/* → ui/state, ui/componentes, ui/theme    │
│  Entrada de datos, mensajes, tablas, navegación y descarga   │
└───────────────────────────┬──────────────────────────────────┘
                            │ dataclasses
┌───────────────────────────▼──────────────────────────────────┐
│ services/                                                    │
│  graficas.py (Matplotlib → PNG)                              │
│  reportes.py (ReportLab → BytesIO, escapado, hash)           │
└───────────────────────────┬──────────────────────────────────┘
                            │ resultados
┌───────────────────────────▼──────────────────────────────────┐
│ core/ (motor puro, sin Streamlit ni ReportLab)               │
│  humedad, granulometria, atterberg, clasificacion,           │
│  gravedad_especifica, proctor, cbr, corte_directo,           │
│  compresion, consolidacion, densidad_campo                   │
└───────────────────────────┬──────────────────────────────────┘
                            │
┌───────────────────────────▼──────────────────────────────────┐
│ utils/                                                       │
│  validaciones.py (conversión, rangos, límites)               │
│  excepciones.py (errores de negocio)                         │
└──────────────────────────────────────────────────────────────┘
```

Reglas:

- `core/` no importa Streamlit, Matplotlib ni ReportLab.
- `services/` no importa Streamlit; recibe resultados ya calculados.
- `ui/` no implementa fórmulas: solo llama a `core/` y presenta.
- `utils/` no conoce ensayos concretos.

## 3. Estructura de archivos

```text
app.py
core/
  __init__.py
  humedad.py
  granulometria.py
  atterberg.py
  clasificacion.py
  gravedad_especifica.py
  proctor.py
  cbr.py
  corte_directo.py
  compresion.py
  consolidacion.py
  densidad_campo.py
services/
  __init__.py
  graficas.py
  reportes.py
ui/
  __init__.py
  state.py
  theme.py
  componentes.py
  demo.py
  pages/
    __init__.py
    _comun.py
    inicio.py
    humedad.py
    granulometria.py
    limites.py
    clasificacion.py
    gravedad_especifica.py
    proctor.py
    cbr.py
    corte_directo.py
    compresion.py
    consolidacion.py
    densidad_campo.py
    informe.py
utils/
  __init__.py
  validaciones.py
  excepciones.py
tests/
  conftest.py
  unit/
  integration/
scripts/
  benchmark.py
```

## 4. Motor de cálculo

Cada ensayo expone funciones puras y dataclasses inmutables:

- `ResultadoHumedad`, `ResultadoGranulometria`, `ResultadoLimiteLiquido`,
  `ResultadoLimitePlastico`, `ResultadoSUCS`, `ResultadoAASHTO`,
  `ResultadoGravedadEspecifica`, `ResultadoProctor`, `ResultadoMoldeCBR`,
  `ResultadoCorteDirecto`, `ResultadoCompresion`, `ResultadoConsolidacion`,
  `ResultadoDensidadCampo`.
- Los resultados incluyen `advertencias` y, cuando aplica, `valido`, `determinado` o
  `motivo`.
- Las entradas aceptan listas, tuplas o diccionarios con claves conocidas para facilitar
  la integración con tablas, pero se normalizan y validan antes de operar.
- Los errores de datos se expresan con `ValidacionError`,
  `DatosInsuficientesError` o `CalculoInvalidoError`; no se devuelven resultados
  “parciales” silenciosos.

### Clasificación separada de los límites

`limite_liquido`, `limite_plastico`, `sucs` y `aashto` son claves independientes. Al
guardar granulometría o límites se invalidan `sucs` y `aashto`, porque dependen de
ellos. Esto evita que una clasificación vieja sobreviva a un cambio de datos.

## 5. Estado de sesión

`ui/state.py` mantiene:

| Clave | Contenido |
|-------|-----------|
| `resultados` | mapa `clave → dataclass` |
| `graficas` | mapa `clave → PNG bytes` |
| `meta_resultados` | fecha, modo, firma de entrada |
| `modo_demo` | demostración/real excluyente |
| `generacion` | contador para reiniciar widgets |
| `informe_bytes` | PDF vigente en memoria |
| `informe_nombre` | nombre de descarga |
| `informe_generado` | fecha del informe |
| `mensaje_global` | aviso de una sola lectura |

Funciones principales:

- `guardar_resultado(clave, resultado, figura, firma)`: guarda, registra procedencia e
  invalida dependientes y el informe.
- `resultado_actual(clave)`: descarta resultados de otro modo.
- `resultado_vigente(clave, firma_actual)`: descarta resultados si los datos visibles
  cambiaron.
- `invalidar(*claves)`: borra resultados/figuras/metadatos e invalida el PDF.
- `cambiar_modo()` y `reiniciar_sesion()`: limpian todo y aumentan `generacion`.
- `clave_widget(nombre)`: incorpora la generación para que los widgets no conserven
  valores del modo anterior.

### Flujo de un cálculo

```text
Entrada Streamlit
  → firma_datos(...)
  → resultado_vigente(clave, firma)   (si existe y coincide, se reutiliza)
  → botón Calcular
      → core.calcular_*(...)
      → services.graficas.grafica_*(resultado) → PNG
      → guardar_resultado(...)
  → componentes.metrica_fila / tabla / mostrar_figura
```

La firma es un SHA-256 estable de los datos de entrada. No se usa para seguridad, sino
para detectar resultados obsoletos.

## 6. Gráficas

`services/graficas.py`:

- Usa Matplotlib con backend no interactivo (`Agg`).
- Cada función devuelve `bytes` PNG, nunca una figura viva.
- `_a_png` guarda en `BytesIO`, cierra la figura con `plt.close(fig)` y devuelve el
  contenido.
- Las gráficas se generan solo al calcular, no en cada rerun.
- El PNG se guarda en `session_state.graficas` y se reutiliza en pantalla y en el PDF.
- Si no hay datos suficientes, devuelve `None` y la interfaz no muestra figura.

Esto evita fugas de memoria por figuras abiertas y recomputaciones innecesarias.

## 7. Informe PDF

`services/reportes.py`:

- `MetadatosInforme` contiene proyecto, solicitante, ubicación, responsable, muestra,
  calicata, profundidad, fecha, observaciones y marca de demostración.
- `ENSAYOS` define orden, título y norma de los 13 resultados auditables (incluye Gs).
- `generar_informe_pdf(metadatos, resultados, figuras, version)`:
  - construye `SimpleDocTemplate` sobre `io.BytesIO`;
  - registra DejaVuSans si está disponible;
  - escapa todo texto con `_escapar` antes de `Paragraph`;
  - calcula un hash SHA-256 del contenido y un identificador `GL-AAAAMMDD-HHMMSS-…`;
  - agrega pie de página con identificador, hash y número de página;
  - lista todos los ensayos, incluidos los pendientes;
  - separa conclusiones automáticas de observaciones del profesional;
  - incorpora figuras válidas y omite las corruptas sin romper el documento;
  - valida que el resultado empiece con `%PDF`;
  - devuelve `bytes`, sin escribir archivos.
- `nombre_informe` sanea el nombre del proyecto y agrega marca temporal.

El detalle de amenazas y controles está en [`seguridad.md`](seguridad.md).

## 8. Interfaz

- `app.py` configura la página, inicializa estado, carga CSS, muestra cabecera y navega
  con un `radio` en la barra lateral.
- `ui/theme.py` inyecta solo CSS constante.
- `ui/componentes.py` concentra título, avisos, errores, tablas, métricas y figuras.
- `ui/pages/_comun.py` ofrece helpers para valores demo/reales, notas de método,
  firmas y guardado.
- `ui/demo.py` contiene datos ficticios claramente marcados; nunca se cargan en modo
  real.
- Cada página declara su norma, unidades, nota de método y estado del resultado.

## 9. Decisiones de diseño

| Decisión | Motivo |
|----------|--------|
| Sin SciPy | Menos dependencias; `np.polyfit`, `np.interp` y `bisect` cubren lo necesario. |
| Dataclasses inmutables | Resultados verificables, sin mutación accidental. |
| Excepciones específicas | Distinguir dato inválido de cálculo imposible y de recurso faltante. |
| PNG en bytes | Desacopla Matplotlib de Streamlit y permite reutilizar en el PDF. |
| PDF en memoria | Evita archivos compartidos, condiciones de carrera y residuos. |
| Hash del contenido | Trazabilidad y detección de cambios en el documento. |
| Invalidación por firma | No mostrar resultados de datos anteriores. |
| Modo demo excluyente | Evitar mezclar datos ficticios con reales. |
| Límite de 500 filas | Protección defensiva ante entradas desproporcionadas. |

## 10. Extensión

Para agregar un ensayo:

1. Cree `core/nuevo.py` con dataclass de resultado, validaciones y función pura.
2. Añada pruebas unitarias con valores calculados a mano y casos inválidos.
3. Cree `services/graficas.grafica_nuevo` si aporta una figura; devuelva PNG y cierre
   la figura.
4. Agregue la clave a `ENSAYOS` en `services/reportes.py` y su resumen/conclusión.
5. Cree `ui/pages/nuevo.py`, regístrelo en `ui/pages/__init__.py` y use
   `guardar_resultado` con firma.
6. Actualice `docs/formulas.md` con variables, unidades, condiciones y referencia.
7. Ejecute pruebas, cobertura, Ruff, Bandit y pip-audit.

No agregue lógica de cálculo en `ui/` ni imports de Streamlit en `core/`.
