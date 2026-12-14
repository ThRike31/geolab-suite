# Auditoría técnica y registro de correcciones

## 1. Alcance y método

Se auditó la versión original del repositorio (commit inicial `b0782b9`, `app.py`
monolítico de ~1229 líneas) y se contrastó con la refactorización actual:

- revisión manual de cada fórmula, validación y flujo de estado;
- comparación línea por línea entre la versión original y `core/`;
- lectura de las 134 páginas del estudio escaneado de referencia para el formato y el
  alcance del informe;
- pruebas unitarias con valores calculados de forma independiente;
- pruebas de integración de PDF, gráficas, estado y arranque de Streamlit;
- Ruff, Bandit y pip-audit.

No se inventaron resultados. Las cifras de pruebas y cobertura corresponden a la
ejecución local registrada en [`pruebas.md`](pruebas.md); los resultados de seguridad,
a la ejecución registrada en [`seguridad.md`](seguridad.md).

## 2. Hallazgos y correcciones

### 2.1 Cálculo y validación

#### A-01 · Granulometría dependiente de la posición de las filas (Alta)

- **Original:** `app.py` tomaba `pct_pasa[6]`, `[7]`, `[9]` y `[12]` para N.º 4,
  N.º 10, N.º 40 y N.º 200. Si el usuario borraba o reordenaba una fila, los índices
  dejaban de corresponder a esos tamices.
- **Corrección:** `core/granulometria.py` identifica cada tamiz por su abertura en mm y
  obtiene el porcentaje que pasa con `porcentaje_pasa_en`, que interpola en
  `log10(abertura)` y devuelve `None` fuera del rango.
- **Evidencia:** `tests/unit/test_granulometria.py::test_tamices_de_referencia`,
  `test_interpolacion_semilogaritmica_en_punto_medio_geometrico`,
  `test_no_se_extrapola_fuera_del_rango`.

#### A-02 · Granulometría con extrapolación y errores silenciados (Alta)

- **Original:** `interp1d(..., fill_value="extrapolate")` y `except Exception: pass`
  podían producir D10/D30/D60 fuera de la curva o dejar la sección vacía sin explicar
  el error. Además, `max(0, 100 - acum)` ocultaba acumulados mayores que 100 %.
- **Corrección:** no se extrapola; se valida que la suma de retenidos no supere el peso
  inicial y que el acumulado no pase de 100 %. Los errores se convierten en mensajes
  específicos. Se eliminó el `except Exception: pass`.
- **Evidencia:** `test_suma_de_retenidos_mayor_que_total`,
  `test_aberturas_duplicadas`, `test_peso_retenido_negativo`,
  `test_falta_tamiz_de_referencia_genera_advertencia`.

#### A-03 · SUCS: límites de finos y símbolos duales incompletos (Alta)

- **Original:** para suelos gruesos con 5–12 % de finos se emitía un símbolo dual
  aunque faltaran Cu/Cc o LL/IP; con finos < 5 % y sin Cu/Cc se declaraba `GP/SP`
  (“mal graduada”) sin datos. La franja `CL-ML` no se distinguía correctamente en todos
  los casos.
- **Corrección:** `core/clasificacion.py` devuelve **indeterminado** cuando faltan los
  datos indispensables, implementa la franja `CL-ML`, los símbolos duales
  `GW-GC`, `GP-GM`, `SW-SC`, `SP-SM`, etc., y separa el comportamiento no plástico.
  Los suelos orgánicos no se infieren como OL/OH/Pt.
- **Evidencia:** `test_sucs_frontera_cl_ml`,
  `test_sucs_grueso_pocos_finos_sin_cu_es_indeterminado`,
  `test_sucs_simbolo_dual_entre_5_y_12_por_ciento`,
  `test_sucs_organico_no_se_infiere`.

#### A-04 · AASHTO: umbrales incompletos y grupo por defecto (Alta)

- **Original:** A-1-a no exigía `p200 ≤ 15`; A-1-b no exigía `p200 ≤ 25`; A-3 no
  exigía `p200 ≤ 10` ni no plasticidad. Cualquier combinación no cubierta caía en
  “A-4, suelo limoso”, un resultado favorable no justificado.
- **Corrección:** se implementaron los umbrales de M 145, A-3 solo para suelo no
  plástico y `p200 ≤ 10`, y se devuelve indeterminado si faltan LL/IP. El índice de
  grupo usa la fórmula correcta: para A-2-6/A-2-7 solo el término de IP; para A-4 a
  A-7 ambos términos.
- **Evidencia:** `test_aashto_a_1_a`, `test_aashto_a_1_b`,
  `test_aashto_a_3_no_plastico`, `test_aashto_a_2_6_y_su_indice_de_grupo`,
  `test_aashto_a_4_y_su_indice_de_grupo`, `test_aashto_a_2_sin_limites_es_indeterminado`.

#### A-05 · Atterberg: dos puntos, sin validación ni rechazo de IP negativo (Media)

- **Original:** aceptaba 2 puntos, no validaba golpes duplicados/positivos, no
  controlaba R² ni el rango 10–40 y permitía `LP > LL` produciendo IP negativa.
- **Corrección:** mínimo 3 puntos, golpes únicos y positivos, advertencia fuera de
  10–40, `R² < 0.90` advertido, LL finito y en rango físico, LP ≥ 2 determinaciones y
  rechazo explícito de `LP > LL`.
- **Evidencia:** `test_menos_de_tres_puntos`, `test_golpes_duplicados`,
  `test_r2_bajo_genera_advertencia`, `test_indice_plasticidad_negativo_se_rechaza`.

#### A-06 · Gravedad específica: temperatura redondeada y valor por defecto (Media)

- **Original:** usaba `int(round(temp))` sobre una tabla de 15–30 °C y, para
  temperaturas fuera de ella, aplicaba `0.99823` en silencio.
- **Corrección:** tabla 4–40 °C con interpolación lineal, rechazo fuera de 4–40 °C,
  validación de masas y denominador positivo, y marca de invalidez fuera de
  1.5 < Gs < 4.0.
- **Evidencia:** `test_densidad_del_agua_interpolada`,
  `test_temperatura_fuera_de_tabla`, `test_denominador_no_positivo`,
  `test_gs_imposible_se_marca_invalida`.

#### A-07 · Proctor: parábola no validada y extrapolación (Alta)

- **Original:** ajustaba la parábola y reportaba MDD/OMC sin comprobar que abriera
  hacia abajo, que el vértice quedara dentro del rango experimental o que los puntos
  respetaran la ZAV.
- **Corrección:** exige 4 puntos con humedades distintas, `a < 0`, OMC dentro de
  `[w_min, w_max]`, MDD y puntos por debajo de la ZAV (tolerancia 0.005 g/cm³),
  `1.5 < Gs < 4.8`, y advierte por R² bajo. Si el vértice cae fuera, el resultado queda
  **no válido** y no se usa como MDD/OMC.
- **Evidencia:** `test_parabola_abre_hacia_arriba`,
  `test_vertice_fuera_del_rango_experimental`, `test_punto_sobre_la_zav`,
  `test_mdd_fisicamente_imposible_por_zav`, `test_humedades_duplicadas`.

#### A-08 · CBR: extrapolación, sin corrección de origen y aptitud no sustentada (Alta)

- **Original:** usaba `interp1d(..., fill_value="extrapolate")`, no aplicaba la
  corrección de origen de ASTM D1883 y etiquetaba el resultado de 56 golpes como
  “CBR al 95 % de la MDD”, asignando categorías de base/subbase/subrasante con un solo
  molde.
- **Corrección:** exige que la curva cubra 0.1" y 0.2", interpola sin extrapolar,
  aplica corrección de origen opcional informando el desplazamiento, adopta el mayor
  CBR entre 0.1" y 0.2" y solo calcula la estimación al 95 % de la MDD por
  interpolación explícita entre al menos dos moldes con densidad, dentro del intervalo
  ensayado. La etiqueta es neutral y no afirma aptitud.
- **Evidencia:** `test_curva_debe_cubrir_0_1_y_0_2`,
  `test_correccion_de_origen_concava`, `test_adopta_el_cbr_de_0_2_si_es_mayor`,
  `test_estimacion_cbr_95_mdd_por_interpolacion`,
  `test_estimacion_fuera_del_intervalo_no_extrapola`.

#### A-09 · Corte directo: dos especímenes y cohesión negativa recortada (Alta)

- **Original:** aceptaba 2 especímenes y hacía `c = max(0, coefs[1])`, ocultando una
  cohesión negativa. No validaba pendiente negativa, áreas, fuerzas ni duplicados.
- **Corrección:** mínimo 3 especímenes, esfuerzos normales distintos, áreas positivas
  (comunes o individuales), `τ > 0`, y resultado **no válido** con motivo si `c < 0` o
  `tan φ < 0`. No se recorta la cohesión. Se advierte por R² y φ fuera de 0–60°.
- **Evidencia:** `test_cohesion_negativa_no_se_recorta`,
  `test_pendiente_negativa_invalida`, `test_menos_de_tres_especimenes`,
  `test_esfuerzos_normales_duplicados`.

#### A-10 · Compresión no confinada: área no física y falla no verificada (Media)

- **Original:** no rechazaba `ε ≥ 100 %` (área corregida nula o negativa), no exigía
  orden de deformaciones ni cargas no negativas y reportaba `qu` sin comprobar si había
  caída posterior.
- **Corrección:** mínimo 3 puntos, deformaciones no decrecientes y `ε < 1`, carga
  positiva, `qu = máx(σ)`, `cu = qu/2` y bandera `falla_definida`; advertencia si no
  hay caída o si `ε_falla > 15 %`.
- **Evidencia:** `test_deformacion_igual_a_la_altura`,
  `test_deformacion_decreciente`, `test_sin_caida_posterior_la_falla_no_esta_definida`,
  `test_deformacion_mayor_al_15_por_ciento_genera_advertencia`.

#### A-11 · Consolidación: `Cs = Cc/5` y `Cc = 0` inventados (Alta)

- **Original:** con menos de dos puntos de descarga asignaba `Cs = Cc/5`; con menos de
  dos puntos de carga asignaba `Cc = 0` y continuaba. No validaba monotonía, fases,
  presiones positivas ni relación de vacíos.
- **Corrección:** `Cc` se calcula con los dos últimos puntos de carga y se valida el
  bloque de carga; `Cs` solo existe si hay al menos dos puntos de descarga válidos; en
  caso contrario se reporta `None` con motivo y no se estima. Se validan presiones,
  deformaciones, `e > 0` y monotonía.
- **Evidencia:** `test_sin_descarga_cs_no_es_determinable`,
  `test_un_solo_punto_de_descarga_no_basta`,
  `test_relacion_de_vacios_creciente_en_carga`, `test_sin_puntos_de_carga`,
  `test_bloque_de_carga_no_continuo`.

#### A-12 · Densidad de campo sin validación física ni criterio neutral (Media)

- **Original:** podía producir volumen o densidad negativos si las masas no cuadraban;
  calculaba compactación relativa sin rango plausible y declaraba “CUMPLE”/“NO CUMPLE”
  como aceptación con base en un solo punto.
- **Corrección:** valida masas, `M_final ≤ M_inicial`, `M_hueco > 0`, densidad seca en
  0.5–3.5 g/cm³ y MDD opcional positiva. La interfaz muestra “compactación relativa
  (referencia)” y recuerda verificar el criterio contractual; el PDF no la presenta
  como aceptación automática.
- **Evidencia:** `test_masa_de_arena_del_hueco_no_positiva`,
  `test_masa_final_mayor_que_inicial`,
  `test_densidad_seca_fuera_de_rango_fisico`,
  `test_sin_mdd_no_calcula_compactacion`.

#### A-13 · Humedad: fórmula correcta, precisión y trazabilidad mejoradas (Baja)

- **Original:** la fórmula `(M_húmedo − M_seco)/(M_seco − M_recipiente)` era correcta,
  pero promediaba valores previamente redondeados a dos decimales y guardaba solo el
  diccionario redondeado.
- **Corrección:** se conserva la fórmula, se calcula el promedio y la desviación con
  precisión completa, se valida cada masa y se guarda el resultado tipado. No se
  presenta como un error matemático lo que era una pérdida de precisión.
- **Evidencia:** `test_promedio_y_desviacion_poblacional`,
  `test_especimen_con_valores_calculados_a_mano`, `test_masa_humeda_menor_que_seca_se_rechaza`.

#### A-14 · Clasificación almacenada junto con Atterberg y sin invalidación (Media)

- **Original:** un único diccionario `atterberg` mezclaba LL, LP, IP, SUCS y AASHTO; al
  recalcular granulometría o límites, la clasificación anterior podía permanecer.
- **Corrección:** claves separadas y dependencias explícitas en `ui/state.py`:
  granulometría, límite líquido y límite plástico invalidan SUCS y AASHTO; guardar
  cualquier resultado invalida el informe.
- **Evidencia:** `test_cambiar_granulometria_invalida_clasificaciones`,
  `test_cambiar_limites_invalida_clasificaciones`,
  `test_guardar_resultado_invalida_informe_generado`.

### 2.2 Informe y seguridad

#### A-15 · PDF escrito en una ruta fija y compartida (Alta)

- **Original:** escribía `Informe_Geotecnico_GeoLab.pdf` en el directorio de trabajo y
  luego lo abría para descargarlo. Dos sesiones podían sobrescribirse; el archivo
  quedaba en disco.
- **Corrección:** se genera en `io.BytesIO`, se devuelve como `bytes` y se descarga con
  nombre único saneado. No se escribe ningún archivo.
- **Evidencia:** `test_nombre_de_informe_es_unico_y_seguro`,
  `test_pdf_valido_y_texto_esperado`; revisión de `services/reportes.py` (sin `open`
  de escritura).

#### A-16 · Texto de usuario sin escapar en ReportLab (Alta)

- **Original:** proyecto, cliente, ubicación, responsable y conclusiones se insertaban
  directamente en `Paragraph`; un `<`, `&` o marcado XML podía romper el PDF o inyectar
  contenido.
- **Corrección:** `_escapar` sustituye `&`, `<` y `>` en todo texto antes de
  `Paragraph`; no se depende de un parser XML. Se conserva el texto literal.
- **Evidencia:** `test_texto_del_usuario_se_escapa_y_se_conserva_literal`,
  `test_metadatos_unicode_generan_pdf_legible`.

#### A-17 · Informe incompleto y con conclusión favorable precargada (Media)

- **Original:** solo listaba ensayos presentes; no indicaba los pendientes. El campo de
  conclusiones venía precargado con un texto que afirmaba aptitud como subrasante, y el
  software no distinguía conclusión automática de observación profesional.
- **Corrección:** tabla de estado con los 13 resultados (procesado/pendiente), aviso de que
  la ausencia no implica resultado favorable, conclusiones automáticas descriptivas y
  sección separada para observaciones del profesional sin texto precargado.
- **Evidencia:** `test_pdf_lista_ensayos_pendientes`,
  `test_pdf_sin_resultados_no_falla`; revisión de `_conclusion_automatica` y de la
  sección 4 del informe.

#### A-18 · Sin trazabilidad documental ni tipografía Unicode (Media)

- **Original:** el PDF no tenía identificador, hash, versión ni pie de página; usaba
  Helvetica, que pierde acentos y símbolos.
- **Corrección:** identificador `GL-…`, hash SHA-256 del contenido, versión, pie con
  página, y registro de DejaVuSans cuando está disponible (con respaldo Helvetica y
  aviso en el log).
- **Evidencia:** `test_hash_documental_cambia_con_los_datos`,
  `test_metadatos_unicode_generan_pdf_legible`,
  `test_nombre_de_informe_es_unico_y_seguro`.

#### A-19 · HTML crudo y patrón no seguro (Media)

- **Original:** se usaba `unsafe_allow_html=True` en varias tarjetas con f-strings. En
  los casos revisados los valores interpolados eran símbolos y textos controlados, no
  se confirmó una inyección explotable; aun así, el patrón permitía que un cambio
  futuro introdujera datos de usuario.
- **Corrección:** HTML crudo limitado al CSS constante y al banner; la única etiqueta
  interpolada (`norma`) se escapa con `html.escape`. No se interpola texto de usuario
  en HTML.
- **Evidencia:** revisión de `ui/theme.py` y `ui/componentes.py`; Bandit sin hallazgos.

#### A-20 · Sin límites de entrada ni auditoría de dependencias (Media)

- **Original:** editores dinámicos sin tope de filas, sin comprobación de NaN/infinito
  y sin CI ni auditoría de dependencias.
- **Corrección:** `utils/validaciones.py` limita a 500 filas, rechaza NaN/infinito,
  booleanos y textos; `.github/workflows/ci.yml` ejecuta Ruff, Bandit, pip-audit y
  pruebas con cobertura en Ubuntu y Windows.
- **Evidencia:** `test_a_float_rechaza_texto_no_numerico_o_no_finito`,
  `test_a_float_rechaza_booleano`, `test_validar_filas_limita_entradas`.

### 2.3 Estado, rendimiento y mantenibilidad

#### A-21 · Resultados obsoletos y mezcla de modos (Alta)

- **Original:** los resultados vivían en `session_state.resultados` sin fecha, firma ni
  dependencia; cambiar un ensayo no invalidaba los demás. El botón “Limpiar todo” no
  reiniciaba todos los widgets.
- **Corrección:** procedencia, firma de datos, dependencias, invalidación del informe,
  modos excluyentes y `generacion` para reiniciar widgets.
- **Evidencia:** `test_guardar_resultado_registra_procedencia_y_figura`,
  `test_firma_distinta_invalida_resultado`, `test_modo_demo_excluyente_limpia_y_aumenta_generacion`,
  `test_reiniciar_sesion_incrementa_generacion`.

#### A-22 · Figuras no cerradas y gráficas repetidas (Baja)

- **Original:** cada cálculo creaba figuras Matplotlib y las mostraba; no se cerraban
  explícitamente. En cada rerun se podían regenerar.
- **Corrección:** las gráficas devuelven PNG, se guardan en `session_state` y la figura
  se cierra en `_a_png`. Se generan solo al calcular.
- **Evidencia:** `tests/integration/test_graficas.py` (12 pruebas de PNG reales);
  revisión de `services/graficas.py`.

#### A-23 · Código muerto y prototipos inválidos (Baja)

- **Original:** convivían `appV0.py`, `Prueba.py`, `prueba 02.py` (alguno con sintaxis
  inválida) y una imagen temporal.
- **Corrección:** se eliminaron; `python -m compileall .` funciona y el repositorio
  queda con un único punto de entrada.
- **Evidencia:** estructura actual y ejecución de `compileall` durante la revisión.

## 3. Lo que se conservó deliberadamente

- La identidad visual GeoLab (paleta azul marino, banner, tarjetas, navegación).
- Los nombres y el orden de los ensayos.
- La fórmula de humedad, la de Gs, la relación de vacíos de consolidación, el ajuste
  de Mohr–Coulomb y el área corregida de compresión, que ya eran correctos.
- La posibilidad de trabajar con datos de demostración, ahora aislada y marcada.
- El uso de ASTM/NTP/AASHTO como referencias, sin reproducir sus textos.

## 4. Verificación final

| Comprobación | Resultado real |
|--------------|----------------|
| `pytest` | 270 aprobadas, 0 fallidas |
| Cobertura de ramas `core/` | 93.26 % (umbral 90 %) |
| `ruff check .` | Sin hallazgos |
| `ruff format --check .` | 69 archivos ya formateados |
| `bandit -q -c pyproject.toml -r core services ui utils app.py` | Sin hallazgos |
| `pip-audit -r requirements.txt` | Sin vulnerabilidades conocidas |

## 5. Riesgos que permanecen

- No hay autenticación ni control de acceso; publicar la app exige proxy, TLS y auth.
- La validación normativa completa depende del laboratorio y del equipo.
- `Cc` por los dos últimos escalones es una simplificación declarada.
- Las estimaciones (CBR 95 % MDD, compactación relativa) son referencias, no
  aceptación automática.
- La cobertura se mide sobre `core/`; la interfaz se verifica con AppTest, no con
  cobertura línea a línea.
- La fuente Unicode puede faltar en algunos sistemas; el PDF tiene respaldo, pero
  puede perder símbolos.
- No se ejecutó el workflow de GitHub Actions en esta revisión; su resultado no se
  afirma. Se verificaron localmente los mismos comandos.
