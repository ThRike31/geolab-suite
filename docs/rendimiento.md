# Rendimiento

## 1. Método

El banco `scripts/benchmark.py` mide, en el equipo local:

- el motor de cálculo completo (13 resultados) con **200 repeticiones**;
- cada una de las 9 gráficas con **20 repeticiones**;
- el informe PDF con 13 resultados y sin figuras, y con 9 figuras, con **5
  repeticiones** cada uno;
- tamaño y tiempo del PDF final.

Cada medición hace un calentamiento previo y reporta mediana, mínimo y máximo. Se usa
`time.perf_counter()`. No se compara contra la versión original porque su lógica estaba
acoplada a Streamlit y no existía un motor ejecutable de forma independiente; afirmar
una mejora porcentual contra ella no sería verificable.

Reproducir:

```bash
python scripts/benchmark.py
```

## 2. Entorno de medición

- Windows, Python 3.14.10.
- Streamlit 1.67.0, NumPy 2.5.5, Pandas 3.1.1, Matplotlib 3.11.2, ReportLab 5.1.0,
  Pillow 13.0.0.
- Equipo de escritorio local; no es un servidor dedicado ni un entorno de CI.
- Backend de Matplotlib `Agg` (sin interfaz interactiva).

## 3. Resultados de la última ejecución

| Operación | Repeticiones | Mediana | Mínimo | Máximo |
|-----------|--------------|---------|--------|--------|
| Motor completo (13 resultados) | 200 | **0.46 ms** | 0.44 ms | 1.17 ms |
| Gráfica granulometría | 20 | 114.92 ms | 103.70 ms | 161.25 ms |
| Gráfica límite líquido | 20 | 69.13 ms | 61.74 ms | 92.98 ms |
| Gráfica plasticidad | 20 | 78.15 ms | 73.02 ms | 173.86 ms |
| Gráfica Proctor | 20 | 98.11 ms | 88.68 ms | 125.38 ms |
| Gráfica CBR | 20 | 87.20 ms | 78.69 ms | 98.60 ms |
| Gráfica corte directo | 20 | 95.20 ms | 83.84 ms | 162.26 ms |
| Gráfica compresión | 20 | 80.51 ms | 73.62 ms | 95.34 ms |
| Gráfica consolidación | 20 | 112.67 ms | 103.38 ms | 160.82 ms |
| Gráfica densidad de campo | 20 | 69.15 ms | 66.51 ms | 77.76 ms |
| Informe PDF (13 resultados, sin figuras) | 5 | **57.84 ms** | 54.51 ms | 103.50 ms |
| Informe PDF (13 resultados + 9 figuras) | 5 | **213.35 ms** | 207.60 ms | 223.33 ms |

PDF con 9 figuras: **468 138 bytes** (≈ 457 KiB), generado en 210.6 ms.

## 4. Interpretación

- El cálculo numérico es despreciable frente al dibujo y al PDF: menos de 1 ms para
  todos los ensayos juntos.
- El costo dominante por gráfica es la creación y el guardado de la figura Matplotlib
  (≈ 0.07–0.11 s). Por eso cada gráfica se genera **solo al calcular**, se guarda como
  PNG en `session_state` y se reutiliza tanto en pantalla como en el PDF, en lugar de
  regenerarse en cada rerun de Streamlit.
- El PDF tarda ≈ 0.06 s sin figuras y ≈ 0.21 s con las 9 figuras; la diferencia
  corresponde sobre todo a la codificación de imágenes.
- Estas cifras son una referencia del equipo local, no una garantía. En CI, en otro
  sistema operativo o con menos memoria pueden variar.

## 5. Medidas aplicadas para evitar trabajo repetido

- Resultados y figuras se guardan por clave con una firma SHA-256 de los datos de
  entrada; si la firma coincide, se reutiliza el resultado.
- Las figuras se devuelven como `bytes` PNG y la figura Matplotlib se cierra con
  `plt.close(fig)`, evitando fugas de memoria.
- No se usa caché de Streamlit sobre datos de usuario (evita retención inadvertida y
  problemas de privacidad).
- El PDF se construye una vez por solicitud y se conserva en memoria hasta que cambian
  los datos; cualquier cambio en un resultado lo invalida.

## 6. Limitaciones

- No se midió concurrencia con múltiples usuarios ni memoria pico.
- No se midió en Linux ni en Python 3.13, que son el entorno de CI.
- Los tiempos incluyen el arranque de fuentes y el primer uso de Matplotlib solo en el
  calentamiento; la mediana refleja ejecuciones en caliente.
- No se afirma una mejora respecto de la versión original: no había una línea base
  equivalente y medible.
