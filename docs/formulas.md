# Fórmulas, variables y condiciones

Este documento describe lo que el motor `core/` calcula realmente. Las normas se citan
como referencia del procedimiento; la aplicación automatiza las operaciones indicadas,
no reproduce el texto normativo ni sustituye el ensayo completo.

## Convenciones generales

- Masas en gramos (g), longitudes en milímetros (mm) salvo indicación, esfuerzos en
  kg/cm², densidades en g/cm³, humedades y porcentajes en %.
- El motor rechaza `None`, texto no numérico, `NaN`, infinito, booleanos y valores
  fuera de rango antes de operar.
- Los resultados se guardan con precisión completa (float) y se redondean solo al
  mostrarlos o al construir el PDF.
- “No determinable” significa que falta un dato o que el resultado quedaría fuera del
  intervalo experimental; no se extrapola y no se rellena con supuestos.
- Un resultado puede ser numérico pero **no válido** cuando incumple una condición
  física; en ese caso se informa el motivo y no debe usarse para diseño.

---

## 1. Contenido de humedad natural

Referencia: ASTM D2216 / NTP 339.127.

Para cada espécimen:

```text
M_agua   = M_recipiente+húmedo − M_recipiente+seco        [g]
M_sólidos = M_recipiente+seco − M_recipiente               [g]
w (%)    = (M_agua / M_sólidos) × 100
```

Condiciones:

- `M_recipiente ≥ 0`; las masas con suelo deben ser finitas y positivas.
- `M_recipiente+húmedo ≥ M_recipiente+seco` (el agua no puede ser negativa).
- `M_recipiente+seco > M_recipiente` (masa de sólidos estrictamente positiva).
- Se exige al menos un espécimen y como máximo 500.

Resumen:

```text
w_prom = media aritmética de w_i
s      = desviación estándar poblacional de w_i
```

Se advierte si el rango relativo entre especímenes supera 20 %. El promedio se calcula
con los valores sin redondear.

---

## 2. Análisis granulométrico por tamizado

Referencia: ASTM D6913 / NTP 339.128.

Cada tamiz se identifica por su **abertura en mm**, no por la posición de la fila. Las
filas se ordenan de mayor a menor abertura.

```text
% retenido parcial_i   = (P_i / P_total) × 100
% retenido acumulado_i = Σ % retenido parcial (hasta i)
% que pasa_i           = 100 − % retenido acumulado_i
```

donde `P_i` es la masa retenida en el tamiz i y `P_total` la masa seca inicial.

Condiciones:

- `P_total > 0`; cada peso retenido `P_i ≥ 0`; no se permiten aberturas duplicadas.
- `Σ P_i ≤ P_total`; si se supera, el balance de masas es inválido.
- El acumulado no puede superar 100 %.
- Las aberturas de referencia 4.75 mm (N.º 4) y 0.075 mm (N.º 200) pueden obtenerse
  por interpolación semilogarítmica entre tamices medidos; si quedan fuera del rango
  ensayado, las fracciones grava/arena/finos son no determinables y se emite una
  advertencia.
- Si el material no retenido supera la mitad del peso total, se advierte para que se
  revise si corresponde al fondo o si faltan fracciones por registrar.

Fracciones (solo si se interpolaron 4.75 mm y 0.075 mm dentro del rango medido):

```text
grava (%) = 100 − % pasa 4.75 mm
arena (%) = % pasa 4.75 mm − % pasa 0.075 mm
finos (%) = % pasa 0.075 mm
```

Interpolación semilogarítmica para D10, D30 y D60: se busca el intervalo de aberturas
que encierra el porcentaje objetivo y se interpola linealmente el porcentaje contra
`log10(abertura)`:

```text
x0 = log10(a0), x1 = log10(a1)
t  = (log10(D) − x0) / (x1 − x0)
D  = 10^(x0 + t·(x1 − x0))
```

No se extrapola: si el porcentaje objetivo está fuera del rango medido, el diámetro es
`None`.

Coeficientes:

```text
Cu = D60 / D10
Cc = D30² / (D10 · D60)
```

Solo se calculan si D10, D30 y D60 son determinables y D10 > 0.

---

## 3. Límites de consistencia (Atterberg)

Referencia: ASTM D4318 / NTP 339.129.

### Límite líquido

Se ajusta por mínimos cuadrados la recta de fluidez:

```text
w = m · log10(N) + b
LL = m · log10(25) + b
```

donde `N` es el número de golpes y `w` la humedad (%). Se exige:

- Al menos **3** determinaciones (ASTM D4318); máximo 500.
- Golpes positivos y sin duplicados.
- Humedad entre 0 y 100 %.
- `0 ≤ LL ≤ 1000 %`; de lo contrario se rechaza por no físico.
- Se advierte si algún `N` queda fuera de 10–40 golpes y si `R² < 0.90`.
- `R² = 1 − SS_res / SS_tot`; si `SS_tot = 0`, se reporta 1.

### Límite plástico e índice de plasticidad

```text
LP = media aritmética de al menos 2 determinaciones (%)
s_LP = desviación estándar poblacional
IP = LL − LP
```

Se rechaza `LP > LL`, porque produciría un índice de plasticidad negativo. Se advierte
si `s_LP > 1.0 %`.

No se implementa el método de un punto: se requieren varias determinaciones.

---

## 4. Clasificación SUCS y AASHTO

### SUCS — ASTM D2487

Entradas: % grava, % arena y % finos de la muestra total (deben sumar 100 % con
tolerancia de 1.5 puntos porcentuales), LL, IP, Cu, Cc, condición no plástica (NP) y
presencia de materia orgánica.

Criterios implementados:

- Finos `≥ 50 %`: suelo fino. Se usa la carta de plasticidad con la línea A
  `IP = 0.73 (LL − 20)`:
  - `LL < 50`: `ML` si `IP < 4`; `CL-ML` si `4 ≤ IP ≤ 7` e `IP ≥ línea A`;
    `CL` si `IP > 7` e `IP ≥ línea A`; en otro caso `ML`.
  - `LL ≥ 50`: `CH` si `IP ≥ línea A`; en otro caso `MH`.
  - Si LL o IP faltan y el suelo no es NP, el resultado es **indeterminado**.
- Finos `< 50 %`: suelo grueso. El prefijo es `G` si `% grava > % arena`; en caso
  contrario `S`.
  - Finos `< 5 %`: se requieren Cu y Cc para decidir `GW/GP` o `SW/SP`. Umbrales:
    grava `Cu ≥ 4`, arena `Cu ≥ 6`, y `1 ≤ Cc ≤ 3` en ambos casos. Sin Cu/Cc el
    resultado es indeterminado.
  - Finos `> 12 %`: se requieren LL e IP para decidir `GC/GM` o `SC/SM`. La fracción
    limo-arcillosa (`CL-ML`) produce el símbolo compuesto `GC-GM` / `SC-SM`.
  - Finos entre 5 % y 12 % inclusive: símbolo dual (por ejemplo `GW-GC`, `SP-SM`);
    exige Cu, Cc, LL e IP.
- Suelos orgánicos: si hay materia orgánica y finos `≥ 5 %`, no se infiere `OL`, `OH`
  ni `Pt`; se marca indeterminado y se explica el motivo.

### AASHTO — M 145 / ASTM D3282

Entradas: `p200`, `p40`, `p10` (% que pasa N.º 200, N.º 40 y N.º 10), LL, IP y NP.
Debe cumplirse `p10 ≥ p40 ≥ p200`.

Grupos implementados:

- `A-1-a`: `p200 ≤ 15`, `p40 ≤ 30`, `p10 ≤ 50`, `IP ≤ 6`.
- `A-1-b`: `p200 ≤ 25`, `p40 ≤ 50`, `IP ≤ 6`.
- `A-3`: `p200 ≤ 10`, `p40 ≥ 51`, no plástico (`IP = 0`).
- `A-2-4`: `LL ≤ 40`, `IP ≤ 10`; `A-2-5`: `LL > 40`, `IP ≤ 10`;
  `A-2-6`: `LL ≤ 40`, `IP > 10`; `A-2-7`: `LL > 40`, `IP > 10`.
- `A-4`: `LL ≤ 40`, `IP ≤ 10`; `A-5`: `LL > 40`, `IP ≤ 10`;
  `A-6`: `LL ≤ 40`, `IP > 10`; `A-7-5`: `IP ≤ LL − 30`;
  `A-7-6`: `IP > LL − 30`.

Si faltan LL/IP para A-2, A-4, A-5, A-6 o A-7, el resultado es indeterminado. No se
usa un grupo “por defecto”.

Índice de grupo (redondeado al entero más cercano, nunca negativo):

```text
A-1-a, A-1-b, A-2-4, A-2-5, A-3:  IG = 0
A-2-6, A-2-7:                    IG = 0.01 · max(0, p200 − 15) · max(0, IP − 10)
A-4 a A-7:                       IG = max(0, p200 − 35) · [0.2 + 0.005 · max(0, LL − 40)]
                                      + 0.01 · max(0, p200 − 15) · max(0, IP − 10)
```

---

## 5. Gravedad específica de los sólidos

Referencia: ASTM D854 / NTP 339.131.

```text
Gs(T)  = Ms / (Ms + M_fw − M_fws)
K(T)   = ρw(T) / ρw(20 °C)
Gs(20) = Gs(T) · K(T)
```

donde:

- `Ms`: masa de suelo seco (g).
- `M_fw`: masa del picnómetro con agua (g).
- `M_fws`: masa del picnómetro con agua y suelo (g).
- `ρw(T)`: densidad del agua a la temperatura T (g/cm³).

La densidad del agua se interpola linealmente entre 4 °C y 40 °C a partir de una tabla
de referencia incluida en el código; `ρw(20 °C) = 0.99820 g/cm³`.

Condiciones:

- Masas positivas y finitas; `M_fws > M_fw`.
- `Ms + M_fw − M_fws > 0`.
- `4 °C ≤ T ≤ 40 °C`; fuera de ese intervalo se rechaza (no se usa un valor por
  defecto).
- Se considera físicamente válido `1.5 < Gs(20) < 4.0`; se advierte si queda fuera del
  rango típico 2.50–3.00 para suelos minerales.

---

## 6. Compactación Proctor

Referencias: ASTM D698 / D1557; NTP 339.141 / 339.142.

Para cada punto:

```text
γd = γh / (1 + w/100)
```

donde `γh` es la densidad húmeda (g/cm³) y `w` la humedad de moldeo (%).

Curva de saturación total (ZAV):

```text
γd_ZAV(w) = Gs · γw / (1 + Gs · w/100)
```

con `γw = 1.0 g/cm³` por defecto (configurable).

Ajuste cuadrático:

```text
γd(w) = a·w² + b·w + c
OMC   = −b / (2a)
MDD   = a·OMC² + b·OMC + c
```

Condiciones de aceptación:

- Al menos **4** puntos con humedades distintas (máximo 200).
- `a < 0`: la parábola debe abrir hacia abajo.
- `0 ≤ OMC ≤ 100 %`; `MDD > 0`.
- `OMC` debe quedar dentro del intervalo experimental `[w_min, w_max]`. Si no, el
  resultado se marca **no válido** por extrapolación.
- Ningún punto puede superar la ZAV más una tolerancia de `0.005 g/cm³`.
- La MDD tampoco puede superar la ZAV evaluada en la OMC.
- `1.5 < Gs < 4.8`.
- Se advierte si `R² < 0.90`.

La ZAV es una cota física, no un criterio de aceptación contractual.

---

## 7. CBR (California Bearing Ratio)

Referencia: ASTM D1883 / NTP 339.145.

```text
CBR(0.1") = P(0.1") / 3000 lb × 100
CBR(0.2") = P(0.2") / 4500 lb × 100
CBR_diseño = max(CBR(0.1"), CBR(0.2"))
```

donde `P` es la carga interpolada en la curva penetración–carga.

Condiciones:

- Al menos 3 puntos, máximo 500; penetraciones finitas, no negativas y estrictamente
  crecientes; cargas finitas y no negativas.
- La curva debe cubrir 0.1" y 0.2". Si no, se rechaza: **no se extrapola**.
- La carga interpolada en 0.1" y 0.2" debe ser positiva.

Corrección de origen (opcional, activada por defecto): si la rama inicial es cóncava
hacia arriba, se busca la secante de mayor pendiente entre puntos con penetración
`≤ 0.1"`. La intersección de esa tangente con el eje de penetración es `x0`:

```text
m  = (q_j − q_i) / (p_j − p_i)
x0 = p_i − q_i / m
p_corregida = p − x0
```

Solo se aplica si `0 < x0 < p_max` y si la curva corregida sigue cubriendo 0.1" y
0.2". Es una aproximación numérica de la corrección gráfica; se informa el
desplazamiento aplicado.

Advertencias: CBR de diseño > 100 % o relación entre CBR 0.1" y 0.2" menor que 0.5.

Estimación al 95 % de la MDD:

```text
γ_objetivo = 0.95 · MDD
CBR_estimado = interpolación lineal de CBR contra densidad seca en γ_objetivo
```

Solo se calcula si hay al menos dos moldes con densidad seca registrada y si
`γ_objetivo` está dentro del intervalo ensayado. Se etiqueta siempre como
**estimación por interpolación**; no reemplaza un CBR de diseño ni se extrapola.

---

## 8. Corte directo

Referencia: ASTM D3080 / NTP 339.171.

```text
τ_i = F_i / A_i
τ = c + σn · tan(φ)
```

Se ajusta una recta por mínimos cuadrados de `τ` contra `σn`:

```text
tan(φ) = pendiente
c      = intercepto
φ      = arctan(tan φ) en grados
R²     = 1 − SS_res / SS_tot
```

Condiciones:

- Al menos **3** especímenes (máximo 50).
- Esfuerzos normales distintos, no negativos; fuerzas no negativas; áreas positivas.
- Área común o área individual por espécimen.
- `τ_i > 0` en todos los especímenes.
- Si `tan φ < 0` o `c < 0`, el resultado se marca **no válido**. La cohesión negativa
  **no se recorta a cero**: se informa, porque suele indicar datos o áreas
  inconsistentes.
- Se advierte si `φ` queda fuera de 0–60° o si `R² < 0.90`.

---

## 9. Compresión no confinada

Referencia: ASTM D2166 / NTP 339.167.

```text
ε   = Δ / H0
A   = A0 / (1 − ε)
σ   = P / A
qu  = máx(σ)
cu  = qu / 2
ε_falla = ε en el máximo × 100
```

donde `Δ` es la deformación axial (mm), `H0` la altura inicial convertida a mm, `A0`
el área inicial (cm²), `P` la carga (kg) y `σ` el esfuerzo (kg/cm²).

Condiciones:

- Al menos 3 puntos (máximo 500); deformaciones no negativas y no decrecientes;
  cargas no negativas; al menos una carga positiva.
- `ε < 1` en todos los puntos; de lo contrario el área corregida deja de ser física.
- `cu = qu/2` es una estimación para suelos saturados; no es una verdad universal.
- La falla se considera definida si después del máximo existe al menos un esfuerzo
  menor. Si la curva no cae, se advierte y se reporta el máximo como `qu`.
- Se advierte si `ε_falla > 15 %`.
- Consistencia por `qu` (kg/cm²): `< 0.25` muy blanda; `< 0.50` blanda; `< 1.00`
  media; `< 2.00` firme; `< 4.00` muy firme; `≥ 4.00` dura.

---

## 10. Consolidación unidimensional

Referencia: ASTM D2435 / NTP 339.154.

Relación de vacíos:

```text
e_i = e0 − (Δh_i / H0) · (1 + e0)
```

donde `Δh_i` es la deformación acumulada (mm) y `H0` la altura inicial (mm).

Índices:

```text
Cc = −(e2 − e1) / (log10(σ2) − log10(σ1))     [últimos dos puntos de carga]
Cs = −pendiente de e contra log10(σ)           [regresión en la rama de descarga]
```

Condiciones:

- `H0 > 0`; `0.1 ≤ e0 ≤ 5.0`; presiones positivas; deformaciones no negativas.
- Al menos 2 puntos (máximo 500); todas las longitudes deben coincidir.
- La fase debe ser “Carga” o “Descarga” (se aceptan variantes sin acentos).
- Los puntos de carga deben formar un bloque continuo al inicio del ensayo, con
  presiones estrictamente crecientes y relación de vacíos decreciente.
- `Cc` se calcula con los dos últimos puntos de carga; se advierte si solo hay dos
  puntos de carga porque la secante es única.
- `Cs` solo se calcula si hay al menos **dos** puntos de descarga válidos, con
  presiones estrictamente decrecientes y relación de vacíos creciente. Si no, `Cs` es
  `None` y se explica que no es determinable. **No se estima como `Cc/5`.**
- Si `Cs > 1.5·Cc`, se advierte.
- Compresibilidad por `Cc`: `< 0.20` baja; `< 0.40` media; `≥ 0.40` alta.

Limitación explícita: el cálculo de `Cc` con los dos últimos escalones es una
simplificación reproducible; no sustituye la construcción de Casagrande ni el análisis
de la curva completa cuando el proyecto lo requiera.

---

## 11. Densidad de campo por cono de arena

Referencia: ASTM D1556 / NTP 339.143.

```text
M_hueco   = M_inicial − M_final − M_cono
V_hueco   = M_hueco / ρ_arena
γ_húmeda  = M_suelo_húmedo / V_hueco
γ_seca    = γ_húmeda / (1 + w/100)
CR (%)    = γ_seca / MDD × 100        [solo si se ingresa MDD]
```

Condiciones:

- Masas positivas; `M_final ≤ M_inicial`; `M_hueco > 0`; `ρ_arena > 0`; `w` entre 0 y
  100 %.
- La densidad seca debe quedar en el intervalo físicamente plausible
  `0.5–3.5 g/cm³`.
- Si no hay MDD, no se calcula compactación relativa y se informa.
- Si `CR > 105 %` o `CR < 90 %`, se advierte.
- `cumple_95` es una comparación aritmética de referencia (`CR ≥ 95 %`). La interfaz y
  el informe indican que el criterio contractual aplicable debe verificarse; no es una
  aceptación automática.

---

## 12. Redondeo y presentación

- Los cálculos usan `float` de doble precisión y no redondean antes de operar.
- La interfaz muestra 2–3 decimales según la magnitud; el PDF usa 3 decimales salvo
  porcentajes y ángulos.
- Valores `None` se presentan como “No determinable”, nunca como cero.
- Los resultados incluyen advertencias y, cuando corresponde, un motivo de invalidez.

---

## 13. Referencias normativas citadas

- ASTM D2216 — Laboratory Determination of Water (Moisture) Content of Soil and Rock.
- ASTM D6913 — Particle-Size Distribution (Gradation) of Soils Using Sieve Analysis.
- ASTM D4318 — Liquid Limit, Plastic Limit, and Plasticity Index of Soils.
- ASTM D2487 — Classification of Soils for Engineering Purposes (USCS).
- AASHTO M 145 / ASTM D3282 — Classification of Soils and Soil-Aggregate Mixtures.
- ASTM D854 — Specific Gravity of Soil Solids by Water Pycnometer.
- ASTM D698 / ASTM D1557 — Laboratory Compaction Characteristics of Soil.
- ASTM D1883 — California Bearing Ratio (CBR) of Laboratory-Compacted Soils.
- ASTM D3080 — Direct Shear Test of Soils Under Consolidated Drained Conditions.
- ASTM D2166 — Unconfined Compressive Strength of Cohesive Soil.
- ASTM D2435 — One-Dimensional Consolidation Properties of Soils.
- ASTM D1556 — Density and Unit Weight of Soil in Place by Sand-Cone Method.
- NTP 339.127, 339.128, 339.129, 339.131, 339.141, 339.142, 339.143, 339.145,
  339.154, 339.167, 339.171 — equivalentes peruanas citadas por la interfaz.

Las ediciones vigentes y los requisitos completos deben consultarse en la norma
aplicable al proyecto.
