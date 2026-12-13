!pip install gradio matplotlib numpy pandas -q
import gradio as gr
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# ==========================================
# MÓDULO 1: CONTENIDO DE HUMEDAD (NTP 339.127)
# ==========================================
def calcular_humedad_ui(muestra_id, masa_recipiente, masa_humeda, masa_seca):
    if masa_recipiente <= 0 or masa_humeda <= 0 or masa_seca <= 0:
        return "❌ Error: Todas las masas deben ser mayores a cero."
    if masa_humeda < masa_seca:
        return "❌ Error: El peso húmedo no puede ser menor al peso seco."
    if masa_seca <= masa_recipiente:
        return "❌ Error: El peso seco debe ser mayor al peso del recipiente."

    masa_agua = masa_humeda - masa_seca
    masa_solidos = masa_seca - masa_recipiente
    humedad = (masa_agua / masa_solidos) * 100

    return (
        f"✅ RESULTADOS DEL ENSAYO (NTP 339.127)\n"
        f"----------------------------------------\n"
        f"Muestra: {muestra_id}\n"
        f"• Masa del agua (Mw): {round(masa_agua, 2)} g\n"
        f"• Masa de sólidos secos (Ms): {round(masa_solidos, 2)} g\n"
        f"• Contenido de humedad (w): {round(humedad, 2)} %"
    )

# ==========================================
# MÓDULO 2: GRANULOMETRÍA (NTP 339.128)
# ==========================================
TAMICES_ESTANDAR = [
    ("3\"", 75.0), ("2\"", 50.0), ("1 1/2\"", 37.5), ("1\"", 25.0),
    ("3/4\"", 19.0), ("3/8\"", 9.5), ("N° 4", 4.75), ("N° 10", 2.00),
    ("N° 20", 0.85), ("N° 40", 0.425), ("N° 60", 0.250), ("N° 100", 0.150),
    ("N° 200", 0.075)
]

def calcular_granulometria_ui(muestra_id, peso_total_seco, tabla_pesos):
    if peso_total_seco is None or peso_total_seco <= 0:
        return "❌ Error: El peso seco total debe ser mayor a 0.", None, None

    filas = tabla_pesos.values.tolist() if isinstance(tabla_pesos, pd.DataFrame) else tabla_pesos

    try:
        pesos_retenidos = []
        for fila in filas:
            val = fila[2]
            if val is None or str(val).strip() == "":
                pesos_retenidos.append(0.0)
            else:
                pesos_retenidos.append(float(str(val).replace(",", ".").strip()))
    except (ValueError, IndexError):
        return "❌ Error: Asegúrate de ingresar solo números válidos en los pesos retenidos.", None, None

    suma_retenida = sum(pesos_retenidos)
    if suma_retenida > peso_total_seco * 1.02:
        return f"❌ Error: La suma de pesos retenidos ({round(suma_retenida, 2)}g) supera el peso inicial ({peso_total_seco}g).", None, None

    resultados = []
    acumulado = 0.0
    aberturas = []
    porcentajes_pasa = []

    for i, (nombre, abertura) in enumerate(TAMICES_ESTANDAR):
        peso_ret = pesos_retenidos[i]
        pct_ret = (peso_ret / peso_total_seco) * 100
        acumulado += pct_ret
        pct_pasa = max(0.0, 100.0 - acumulado)
        
        aberturas.append(abertura)
        porcentajes_pasa.append(pct_pasa)
        
        resultados.append([
            nombre, abertura, round(peso_ret, 2),
            round(pct_ret, 2), round(acumulado, 2), round(pct_pasa, 2)
        ])

    pasa_n4 = porcentajes_pasa[6]
    pasa_n200 = porcentajes_pasa[12]
    pct_grava = 100.0 - pasa_n4
    pct_arena = pasa_n4 - pasa_n200
    pct_finos = pasa_n200

    def obtener_dx(dx_target):
        p_inv = porcentajes_pasa[::-1]
        a_inv = aberturas[::-1]
        if dx_target < min(p_inv) or dx_target > max(p_inv):
            return None
        log_d = np.interp(dx_target, p_inv, np.log10(a_inv))
        return 10 ** log_d

    d10, d30, d60 = obtener_dx(10), obtener_dx(30), obtener_dx(60)

    texto_cu_cc = "No aplicable (Faltan datos en curva para D10/D30/D60)"
    if d10 and d30 and d60 and d10 > 0:
        cu = d60 / d10
        cc = (d30 ** 2) / (d10 * d60)
        texto_cu_cc = (
            f"• D10: {round(d10, 3)} mm | D30: {round(d30, 3)} mm | D60: {round(d60, 3)} mm\n"
            f"• Coef. Uniformidad (Cu): {round(cu, 2)}\n"
            f"• Coef. Curvatura (Cc): {round(cc, 2)}"
        )

    resumen = (
        f"✅ REPORTE GRANULOMÉTRICO (NTP 339.128) - {muestra_id}\n"
        f"==================================================\n"
        f"• Grava (> 4.75 mm): {round(pct_grava, 2)} %\n"
        f"• Arena (4.75 mm - 0.075 mm): {round(pct_arena, 2)} %\n"
        f"• Finos (< 0.075 mm): {round(pct_finos, 2)} %\n"
        f"--------------------------------------------------\n"
        f"{texto_cu_cc}"
    )

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.semilogx(aberturas, porcentajes_pasa, marker='o', color='#1f77b4', linewidth=2)
    ax.invert_xaxis()
    ax.set_xlim(100, 0.01)
    ax.set_ylim(0, 105)
    ax.grid(True, which="both", ls="-", alpha=0.4)
    ax.set_title(f"Curva Granulométrica - {muestra_id}", fontsize=12, fontweight='bold')
    ax.set_xlabel("Abertura del Tamiz (mm) - Escala Logarítmica")
    ax.set_ylabel("Porcentaje que Pasa (%)")
    ax.axvline(4.75, color='orange', linestyle='--', alpha=0.7, label='Tamiz N°4 (4.75mm)')
    ax.axvline(0.075, color='red', linestyle='--', alpha=0.7, label='Tamiz N°200 (0.075mm)')
    ax.legend()
    plt.tight_layout()

    df_resultados = pd.DataFrame(
        resultados,
        columns=["Tamiz", "Abertura (mm)", "Peso Ret. (g)", "% Retenido", "% Ret. Acum.", "% Pasa"]
    )
    return resumen, df_resultados, fig

# ==========================================
# MÓDULO 3: LÍMITES DE ATTERBERG Y SUCS
# ==========================================
def clasificar_sucs(grava, arena, finos, cu, cc, ll, ip, es_np):
    """Clasificación geotécnica según ASTM D2487 (Suelos inorgánicos)."""
    def tipo_fino(ll_val, ip_val, np_flag):
        if np_flag or ip_val < 4:
            return "MH" if ll_val >= 50 else "ML"
        linea_a = 0.73 * (ll_val - 20.0)
        if 4 <= ip_val <= 7 and ip_val >= linea_a and ll_val < 50:
            return "CL-ML"
        if ip_val >= linea_a:
            return "CH" if ll_val >= 50 else "CL"
        else:
            return "MH" if ll_val >= 50 else "ML"

    # 1. Suelos Finos (>= 50% pasa N°200)
    if finos >= 50.0:
        simbolo = tipo_fino(ll, ip, es_np)
        nombres = {
            "CL": "Arcilla de baja plasticidad",
            "CH": "Arcilla de alta plasticidad",
            "ML": "Limo de baja plasticidad",
            "MH": "Limo elástico de alta plasticidad",
            "CL-ML": "Arcilla limosa de baja plasticidad"
        }
        return simbolo, nombres[simbolo]

    # 2. Suelos Gruesos (< 50% pasa N°200)
    es_grava = grava > arena
    prefijo = "G" if es_grava else "S"
    nombre_base = "Grava" if es_grava else "Arena"

    # Evaluar gradación (Well-graded vs Poorly-graded)
    bien_gradado = False
    if cu is not None and cc is not None:
        if es_grava and cu >= 4.0 and 1.0 <= cc <= 3.0:
            bien_gradado = True
        elif not es_grava and cu >= 6.0 and 1.0 <= cc <= 3.0:
            bien_gradado = True
    grad_letra = "W" if bien_gradado else "P"
    grad_texto = "bien gradada" if bien_gradado else "mal gradada"

    # Evaluar plasticidad de los finos presentes
    fino_cat = tipo_fino(ll, ip, es_np)
    fino_letra = "C" if fino_cat in ["CL", "CH"] else ("C-M" if fino_cat == "CL-ML" else "M")
    fino_texto = "arcillosa" if fino_letra == "C" else ("limo-arcillosa" if fino_letra == "C-M" else "limosa")

    if finos < 5.0:
        simbolo = f"{prefijo}{grad_letra}"
        descripcion = f"{nombre_base} {grad_texto}"
    elif finos > 12.0:
        if fino_cat == "CL-ML":
            simbolo = f"{prefijo}C-{prefijo}M"
            descripcion = f"{nombre_base} limo-arcillosa"
        else:
            simbolo = f"{prefijo}{fino_letra}"
            descripcion = f"{nombre_base} {fino_texto}"
    else:
        # Casos de frontera (5% <= finos <= 12%) -> Doble símbolo
        if fino_cat == "CL-ML":
            simbolo = f"{prefijo}{grad_letra}-{prefijo}C-{prefijo}M"
        else:
            simbolo = f"{prefijo}{grad_letra}-{prefijo}{fino_letra}"
        descripcion = f"{nombre_base} {grad_texto} con finos ({fino_texto})"

    return simbolo, descripcion

def calcular_atterberg_ui(muestra_id, es_np, tabla_ll, tabla_lp, pct_grava, pct_arena, pct_finos, cu_val, cc_val):
    # Validar suma granulométrica para SUCS
    if abs((pct_grava + pct_arena + pct_finos) - 100.0) > 1.5:
        return "❌ Error SUCS: La suma de Grava + Arena + Finos debe ser igual a 100%.", None

    golpes_validos = []
    humedades_ll = []
    humedades_lp = []

    if not es_np:
        # Procesar Límite Líquido
        filas_ll = tabla_ll.values.tolist() if isinstance(tabla_ll, pd.DataFrame) else tabla_ll
        try:
            for fila in filas_ll:
                if fila[0] in [None, ""] or fila[2] in [None, ""] or fila[3] in [None, ""]:
                    continue
                n_golpes = float(str(fila[0]).replace(",", "."))
                mc = float(str(fila[1]).replace(",", "."))
                mcms = float(str(fila[2]).replace(",", "."))
                mcds = float(str(fila[3]).replace(",", "."))
                if n_golpes <= 0 or mcms < mcds or mcds <= mc:
                    return "❌ Error en tabla de Límite Líquido: Verifica que los pesos sean coherentes (Mh > Ms > Tara).", None
                w = ((mcms - mcds) / (mcds - mc)) * 100.0
                golpes_validos.append(n_golpes)
                humedades_ll.append(w)
        except ValueError:
            return "❌ Error: Ingresa solo valores numéricos en la tabla de Límite Líquido.", None

        if len(golpes_validos) < 2:
            return "❌ Error: Se requieren al menos 2 puntos válidos para trazar la curva de Límite Líquido.", None

        # Regresión lineal: w = m * log10(N) + b
        log_n = np.log10(golpes_validos)
        pendiente, intercepto = np.polyfit(log_n, humedades_ll, 1)
        ll_calculado = pendiente * np.log10(25.0) + intercepto

        # Procesar Límite Plástico
        filas_lp = tabla_lp.values.tolist() if isinstance(tabla_lp, pd.DataFrame) else tabla_lp
        try:
            for fila in filas_lp:
                if fila[1] in [None, ""] or fila[2] in [None, ""]:
                    continue
                mc = float(str(fila[0]).replace(",", "."))
                mcms = float(str(fila[1]).replace(",", "."))
                mcds = float(str(fila[2]).replace(",", "."))
                if mcms < mcds or mcds <= mc:
                    return "❌ Error en tabla de Límite Plástico: Verifica los pesos ingresados.", None
                w_p = ((mcms - mcds) / (mcds - mc)) * 100.0
                humedades_lp.append(w_p)
        except ValueError:
            return "❌ Error: Ingresa solo valores numéricos en la tabla de Límite Plástico.", None

        if len(humedades_lp) == 0:
            return "❌ Error: Ingresa al menos 1 determinación para el Límite Plástico (o marca 'Suelo No Plástico').", None

        lp_calculado = np.mean(humedades_lp)
        ip_calculado = ll_calculado - lp_calculado
        if ip_calculado < 0:
            return "❌ Error: El Límite Plástico resultó mayor al Límite Líquido. Revisa los datos o marca No Plástico.", None
    else:
        ll_calculado, lp_calculado, ip_calculado = 0.0, 0.0, 0.0

    # Clasificación SUCS
    simbolo_sucs, desc_sucs = clasificar_sucs(
        pct_grava, pct_arena, pct_finos, cu_val, cc_val, ll_calculado, ip_calculado, es_np
    )

    if es_np:
        resumen_limites = "• Estado: Suelo No Plástico (NP)\n• Límite Líquido (LL): NP | Límite Plástico (LP): NP | Índice Plasticidad (IP): NP"
    else:
        resumen_limites = (
            f"• Límite Líquido (LL a 25 golpes): {round(ll_calculado, 1)} %\n"
            f"• Límite Plástico (LP promedio): {round(lp_calculado, 1)} %\n"
            f"• Índice de Plasticidad (IP = LL - LP): {round(ip_calculado, 1)} %"
        )

    reporte = (
        f"✅ REPORTE DE CONSISTENCIA Y CLASIFICACIÓN SUCS - {muestra_id}\n"
        f"=================================================================\n"
        f"{resumen_limites}\n"
        f"-----------------------------------------------------------------\n"
        f"🏷️ CLASIFICACIÓN SUCS (ASTM D2487): {simbolo_sucs}\n"
        f"📋 Descripción del Suelo: {desc_sucs}"
    )

    # Generar Gráfica Doble: Curva de Fluidez + Carta de Plasticidad
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))

    # Subplot 1: Curva de Fluidez
    if not es_np:
        n_rango = np.linspace(10, 45, 50)
        w_rango = pendiente * np.log10(n_rango) + intercepto
        ax1.semilogx(n_rango, w_rango, color='#2ca02c', linestyle='--', label='Recta de fluidez')
        ax1.scatter(golpes_validos, humedades_ll, color='#1f77b4', s=60, zorder=5, label='Puntos ensayo')
        ax1.scatter([25], [ll_calculado], color='red', s=90, zorder=6, label=f'LL (25 golpes) = {round(ll_calculado, 1)}%')
        ax1.axvline(25, color='red', linestyle=':', alpha=0.7)
        ax1.axhline(ll_calculado, color='red', linestyle=':', alpha=0.7)
        ax1.set_xlim(10, 45)
        ax1.set_xticks([10, 15, 20, 25, 30, 40])
        ax1.get_xaxis().set_major_formatter(plt.ScalarFormatter())
        ax1.grid(True, which="both", ls="-", alpha=0.4)
        ax1.legend()
    else:
        ax1.text(0.5, 0.5, "Suelo No Plástico (NP)\nSin curva de fluidez", ha='center', va='center', fontsize=11)
    ax1.set_title("Curva de Fluidez (Límite Líquido)", fontweight='bold')
    ax1.set_xlabel("Número de Golpes (N) - Escala Log")
    ax1.set_ylabel("Contenido de Humedad (%)")

    # Subplot 2: Carta de Plasticidad de Casagrande
    ll_axis = np.linspace(0, 100, 200)
    linea_a = 0.73 * (ll_axis - 20)
    linea_u = 0.90 * (ll_axis - 8)

    ax2.plot(ll_axis, np.maximum(0, linea_a), color='black', linewidth=1.8, label='Línea A: IP = 0.73(LL - 20)')
    ax2.plot(ll_axis, np.maximum(0, linea_u), color='gray', linestyle='--', linewidth=1.2, label='Línea U: IP = 0.90(LL - 8)')
    ax2.axvline(50, color='blue', linestyle='-.', alpha=0.7, label='LL = 50% (Alta/Baja plast.)')
    
    # Zona CL-ML
    ax2.fill_between([10, 29.6], 4, 7, color='orange', alpha=0.25, label='Zona CL-ML')
    
    # Etiquetas de zonas
    ax2.text(35, 22, "CL", fontsize=12, fontweight='bold', color='#333333')
    ax2.text(70, 45, "CH", fontsize=12, fontweight='bold', color='#333333')
    ax2.text(35, 5, "ML", fontsize=12, fontweight='bold', color='#333333')
    ax2.text(70, 18, "MH", fontsize=12, fontweight='bold', color='#333333')

    if not es_np:
        ax2.scatter([ll_calculado], [ip_calculado], color='red', s=110, zorder=10, edgecolors='black',
                    label=f'Muestra ({round(ll_calculado,1)}%, {round(ip_calculado,1)}%)')

    ax2.set_xlim(0, 100)
    ax2.set_ylim(0, 60)
    ax2.grid(True, alpha=0.4)
    ax2.set_title("Carta de Plasticidad de Casagrande", fontweight='bold')
    ax2.set_xlabel("Límite Líquido - LL (%)")
    ax2.set_ylabel("Índice de Plasticidad - IP (%)")
    ax2.legend(loc='upper left', fontsize=8)

    plt.tight_layout()
    return reporte, fig

# Datos de ejemplo
datos_ejemplo_tamices = [
    ["3\"", 75.0, 0.0], ["2\"", 50.0, 0.0], ["1 1/2\"", 37.5, 45.0],
    ["1\"", 25.0, 80.0], ["3/4\"", 19.0, 110.0], ["3/8\"", 9.5, 140.0],
    ["N° 4", 4.75, 125.0], ["N° 10", 2.00, 150.0], ["N° 20", 0.85, 130.0],
    ["N° 40", 0.425, 95.0], ["N° 60", 0.250, 60.0], ["N° 100", 0.150, 35.0],
    ["N° 200", 0.075, 18.0]
]

datos_ejemplo_ll = [
    [32, 20.10, 38.50, 33.40],
    [24, 20.50, 40.20, 34.50],
    [17, 19.80, 39.10, 33.20]
]

datos_ejemplo_lp = [
    [18.20, 26.40, 24.90],
    [18.50, 27.10, 25.50]
]

# ==========================================
# INTERFAZ PRINCIPAL CON 3 PESTAÑAS
# ==========================================
with gr.Blocks() as app:
    gr.Markdown("# 🏗️ Sistema Automatizado de Mecánica de Suelos")
    gr.Markdown("Plataforma integral de cálculo geotécnico bajo normativas **ASTM / NTP**.")

    with gr.Tabs():
        # PESTAÑA 1: HUMEDAD
        with gr.Tab("1. Contenido de Humedad"):
            with gr.Row():
                with gr.Column():
                    m1_id = gr.Textbox(label="ID Muestra", value="C-1 (Prof. 1.50m)")
                    m1_mc = gr.Number(label="Masa recipiente vacío - Mc (g)", value=25.40)
                    m1_mcms = gr.Number(label="Masa recipiente + suelo húmedo - Mcms (g)", value=145.80)
                    m1_mcds = gr.Number(label="Masa recipiente + suelo seco - Mcds (g)", value=128.10)
                    btn_m1 = gr.Button("Calcular Humedad", variant="primary")
                with gr.Column():
                    out_m1 = gr.Textbox(label="Resultados", lines=7)
            btn_m1.click(calcular_humedad_ui, inputs=[m1_id, m1_mc, m1_mcms, m1_mcds], outputs=out_m1)

        # PESTAÑA 2: GRANULOMETRÍA
        with gr.Tab("2. Granulometría por Tamizado"):
            with gr.Row():
                with gr.Column(scale=1):
                    m2_id = gr.Textbox(label="ID Muestra", value="C-1 (Prof. 1.50m)")
                    m2_peso = gr.Number(label="Peso Seco Total Inicial (g)", value=1000.0)
                    gr.Markdown("### Ingresa el Peso Retenido (g) por tamiz:")
                    m2_tabla = gr.Dataframe(
                        headers=["Tamiz", "Abertura (mm)", "Peso Retenido (g)"],
                        value=datos_ejemplo_tamices,
                        datatype=["str", "number", "number"],
                        interactive=True
                    )
                    btn_m2 = gr.Button("Procesar Granulometría", variant="primary")
                with gr.Column(scale=1):
                    out_m2_texto = gr.Textbox(label="Resumen de Fracciones y Coeficientes", lines=8)
                    out_m2_grafica = gr.Plot(label="Curva Granulométrica")
                    out_m2_tabla = gr.Dataframe(label="Tabla de Cálculo Completa")
            btn_m2.click(calcular_granulometria_ui, inputs=[m2_id, m2_peso, m2_tabla], outputs=[out_m2_texto, out_m2_tabla, out_m2_grafica])

        # PESTAÑA 3: LÍMITES DE ATTERBERG Y SUCS
        with gr.Tab("3. Límites de Atterberg y SUCS"):
            with gr.Row():
                with gr.Column(scale=1):
                    m3_id = gr.Textbox(label="ID Muestra", value="C-1 (Prof. 1.50m)")
                    m3_np = gr.Checkbox(label="Suelo No Plástico (NP)", value=False)
                    
                    gr.Markdown("### Datos Límite Líquido (Copa de Casagrande)")
                    m3_tabla_ll = gr.Dataframe(
                        headers=["N° Golpes", "Tara Mc (g)", "Húmedo Mcms (g)", "Seco Mcds (g)"],
                        value=datos_ejemplo_ll,
                        datatype=["number", "number", "number", "number"],
                        interactive=True
                    )
                    
                    gr.Markdown("### Datos Límite Plástico (Rollitos)")
                    m3_tabla_lp = gr.Dataframe(
                        headers=["Tara Mc (g)", "Húmedo Mcms (g)", "Seco Mcds (g)"],
                        value=datos_ejemplo_lp,
                        datatype=["number", "number", "number"],
                        interactive=True
                    )

                    gr.Markdown("### Datos Granulométricos (para Clasificación SUCS)")
                    with gr.Row():
                        m3_grava = gr.Number(label="% Grava", value=12.0)
                        m3_arena = gr.Number(label="% Arena", value=30.0)
                        m3_finos = gr.Number(label="% Finos (<N°200)", value=58.0)
                    with gr.Row():
                        m3_cu = gr.Number(label="Cu (si aplica)", value=0.0)
                        m3_cc = gr.Number(label="Cc (si aplica)", value=0.0)

                    btn_m3 = gr.Button("Calcular Límites y Clasificar SUCS", variant="primary")

                with gr.Column(scale=1):
                    out_m3_texto = gr.Textbox(label="Resultados de Atterberg y Clasificación SUCS", lines=8)
                    out_m3_grafica = gr.Plot(label="Curva de Fluidez y Carta de Plasticidad")

            btn_m3.click(
                calcular_atterberg_ui,
                inputs=[m3_id, m3_np, m3_tabla_ll, m3_tabla_lp, m3_grava, m3_arena, m3_finos, m3_cu, m3_cc],
                outputs=[out_m3_texto, out_m3_grafica]
            )

app.launch(share=True)