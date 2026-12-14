# Seguridad

## 1. Alcance y modelo de amenazas

GeoLab Suite es una aplicación Streamlit que procesa datos introducidos manualmente y
genera gráficas y un PDF. No tiene autenticación propia, base de datos, carga de
archivos ni integraciones externas. El despliegue previsto es local o en una red
controlada.

Activos a proteger:

- datos de proyecto y muestras introducidos por el usuario;
- resultados y su trazabilidad;
- disponibilidad del proceso Streamlit;
- integridad del PDF generado.

Amenazas consideradas:

1. Inyección de HTML/JavaScript en la interfaz mediante texto de usuario.
2. Inyección de marcado XML en ReportLab y caída o manipulación del PDF.
3. Archivos compartidos, sobrescritura entre sesiones y residuos en disco.
4. Mezcla de datos reales con datos de demostración.
5. Entradas no finitas, negativas, duplicadas o desproporcionadas que agotan recursos
   o producen resultados absurdos.
6. Dependencias con vulnerabilidades conocidas.
7. Exposición de trazas internas o mensajes engañosos.
8. Acceso no autorizado si la aplicación se publica sin proxy.

Quedan fuera del alcance: autenticación, autorización, cifrado en reposo, auditoría de
servidor, seguridad de la red y protección contra un atacante con control del sistema
operativo.

## 2. Controles implementados

### 2.1 Validación de entrada

`utils/validaciones.py` convierte y valida antes de calcular:

- rechazo de `None`, texto no numérico, `NaN`, `±inf`, booleanos y cadenas vacías;
- aceptación de coma decimal sin ambigüedad;
- rangos explícitos (positivos, no negativos, porcentajes 0–100);
- longitudes alineadas entre vectores;
- máximo de **500 filas** por entrada y máximo de 4000 caracteres por texto;
- límites adicionales por ensayo (por ejemplo, 200 puntos Proctor, 50 especímenes de
  corte, 10 moldes CBR).

Los errores se expresan con excepciones de negocio y mensajes claros; no se usa
`except Exception: pass`. La única captura amplia es la de ReportLab en
`services/reportes.py`, que **vuelve a lanzar** como `GeoLabError` y registra el
contexto; no silencia el fallo.

### 2.2 HTML y XSS

`unsafe_allow_html=True` aparece solo en:

- `ui/theme.py`: CSS constante sin interpolación;
- `ui/componentes.py`: banner constante y una etiqueta `norma` escapada con
  `html.escape`.

No se interpola texto de usuario en HTML. No se usa `st.components.v1.html`, `eval`,
`exec`, `pickle`, `subprocess` ni llamadas de red. Las tablas y mensajes usan las APIs
nativas de Streamlit, que escapan el contenido.

### 2.3 PDF

- Todo texto pasa por `_escapar`, que sustituye `&`, `<` y `>` antes de `Paragraph`.
- El documento se construye en `io.BytesIO`; no se escribe en disco.
- El nombre de descarga se sanea: solo letras, números, guiones, guiones bajos y
  espacios; se recorta a 60 caracteres y lleva marca temporal.
- Las figuras se validan con Pillow; una imagen corrupta se omite sin romper el PDF.
- El PDF se verifica con la firma `%PDF` antes de devolverlo.
- El contenido incluye hash SHA-256 e identificador único para trazabilidad.

### 2.4 Estado y aislamiento

- Resultados, figuras y metadatos viven en `st.session_state`, aislados por sesión de
  Streamlit.
- Cada resultado guarda modo, fecha y firma de los datos de entrada.
- Cambiar los datos invalida el resultado y el informe.
- Los modos demostración y real son excluyentes; al cambiar se limpia todo y se
  incrementa la generación de widgets.
- No se comparten archivos ni rutas entre sesiones.

### 2.5 Configuración

`.streamlit/config.toml`:

```toml
[server]
headless = true
maxUploadSize = 50
enableXsrfProtection = true
enableCORS = true

[browser]
gatherUsageStats = false
```

No se implementa carga de archivos; `maxUploadSize` queda como límite defensivo si se
añade en el futuro. `.gitignore` excluye `venv/`, cachés, PDFs, PNGs, `.env` y
`.streamlit/secrets.toml`.

### 2.6 Dependencias y CI

- Versiones fijadas en `requirements.txt` y `requirements-dev.txt`.
- `pyproject.toml` fija Python ≥ 3.11 y configura Bandit.
- `.github/workflows/ci.yml` ejecuta en Ubuntu y Windows: Ruff, Bandit, pip-audit,
  pruebas y cobertura con umbral 90 %.
- No se publica ni se empuja nada sin autorización.

## 3. Resultados reales de las herramientas

Ejecutados en Windows, Python 3.14.10, el 2026-12-13.

### Bandit 1.9.4

```powershell
bandit -q -c pyproject.toml -r core services ui utils app.py
```

Resultado:

```text
No issues identified.
Código escaneado: 5219 líneas
Issues: 0 (Low 0, Medium 0, High 0)
Código de salida: 0
```

La primera ejecución detectó `B406` por `xml.sax.saxutils.escape`. Se sustituyó por un
escapado explícito de `&`, `<` y `>` en `services/reportes.py`, y la ejecución posterior
quedó limpia. No se usó `#nosec`.

### pip-audit 2.10.1

```powershell
pip-audit -r requirements.txt
```

Resultado:

```text
No known vulnerabilities found
Código de salida: 0
```

También se ejecutó `pip-audit --local` con el mismo resultado.

Nota honesta: `pip-audit -r requirements.txt --strict` falló en este equipo porque
pip-audit intentó actualizar `pip`, `wheel` y `setuptools` en un entorno temporal y esa
operación no pudo completarse. El fallo fue de la herramienta, no un hallazgo de
vulnerabilidad. Por eso el workflow usa la forma sin `--strict`, que sí completó y
devolvió “No known vulnerabilities found”. No se afirma que `--strict` pase.

### Ruff 0.17.7

```powershell
ruff check .
ruff format --check .
```

Resultado:

```text
All checks passed!
69 files already formatted
```

## 4. Riesgos residuales

| Riesgo | Nivel | Mitigación actual | Recomendación |
|--------|-------|-------------------|---------------|
| Sin autenticación ni autorización | Alto si se publica | Uso local/red controlada | Proxy con TLS, SSO/auth, listas de acceso y límites de sesión |
| Streamlit sirve HTTP por defecto | Medio | Configuración local | Terminar TLS en proxy inverso; no exponer el puerto directamente |
| DoS por muchas sesiones o PDFs grandes | Medio | Límite de filas, PDF en memoria | Límites de concurrencia, timeout y cuotas por usuario |
| Dependencias futuras vulnerables | Medio | Versiones fijadas + pip-audit en CI | Renovación programada y revisión de avisos |
| Fuente Unicode ausente | Bajo | Respaldo Helvetica y log | Incluir DejaVuSans en la imagen de despliegue |
| Sin CSP ni cabeceras de seguridad propias | Bajo/Medio | Streamlit + proxy | Añadir cabeceras en el proxy |
| Datos en memoria del servidor | Medio | Aislamiento por sesión |Política de retención y cierre de sesión |
| Errores de laboratorio no detectables por software | Alto (técnico) | Validaciones físicas y advertencias | Revisión y firma de profesional competente |
| Ausencia de auditoría de acciones | Bajo | Metadatos por resultado | Log de auditoría si se usa multiusuario |

## 5. Recomendaciones antes de publicar

1. Colocar detrás de un proxy con TLS, autenticación y control de acceso.
2. Deshabilitar el acceso público al puerto de Streamlit.
3. Añadir cabeceras `Content-Security-Policy`, `X-Content-Type-Options` y
   `Referrer-Policy` en el proxy.
4. Definir retención de sesiones y limpieza al cerrar.
5. Ejecutar `pip-audit` y Bandit en cada cambio; revisar avisos de dependencias.
6. No cargar datos reales de clientes en el modo demostración ni en entornos públicos.
7. Revisar los límites de filas y el tamaño de PDF si se esperan entradas grandes.
8. Mantener el principio de que el software no emite juicios de aptitud ni reemplaza la
   firma profesional.

## 6. Conclusión

En el estado actual, y para el alcance local/académico, no se identificaron
vulnerabilidades explotables en el código revisado con Bandit ni dependencias con
vulnerabilidades conocidas según pip-audit. La aplicación no es un servicio multiusuario
endurecido: publicarla exige los controles de red y autenticación indicados.
