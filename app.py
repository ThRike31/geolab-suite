"""
╔══════════════════════════════════════════════════════════════════╗
║  GeoLab Suite v2.0                                              ║
║  Sistema Automatizado de Procesamiento Geotécnico               ║
║  Normativas: ASTM • NTP • AASHTO M 145                         ║
║  Curso: Mecánica de Suelos — Proyecto Final                     ║
╚══════════════════════════════════════════════════════════════════╝
"""

import streamlit as st
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import os
import io
from datetime import datetime
from scipy.interpolate import interp1d
from reportlab.lib.pagesizes import letter
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    Image as RLImage, PageBreak, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch

# ═══════════════════════════════════════════════
#  CONFIGURACIÓN DE PÁGINA
# ═══════════════════════════════════════════════
st.set_page_config(
    page_title="GeoLab Suite — Mecánica de Suelos",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ═══════════════════════════════════════════════
#  CSS PROFESIONAL CON ANIMACIONES
# ═══════════════════════════════════════════════
st.markdown("""
<style>
/* ---- Tipografía y Fondo ---- */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
.main { background: linear-gradient(135deg, #f5f7fa 0%, #e4e9f0 100%); }
.block-container { padding: 1.5rem 2rem 2rem 2rem; max-width: 1200px; }

/* ---- Animaciones ---- */
@keyframes fadeInUp {
    from { opacity: 0; transform: translateY(30px); }
    to   { opacity: 1; transform: translateY(0); }
}
@keyframes slideInLeft {
    from { opacity: 0; transform: translateX(-40px); }
    to   { opacity: 1; transform: translateX(0); }
}
@keyframes pulse {
    0%, 100% { transform: scale(1); }
    50%      { transform: scale(1.03); }
}
@keyframes gradientFlow {
    0%   { background-position: 0% 50%; }
    50%  { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
}

/* ---- Header animado ---- */
.geolab-header {
    background: linear-gradient(135deg, #0f172a, #1e3a5f, #0f172a);
    background-size: 200% 200%;
    animation: gradientFlow 6s ease infinite, fadeInUp 0.8s ease-out;
    padding: 2rem 2.5rem;
    border-radius: 16px;
    margin-bottom: 1.5rem;
    color: white;
    box-shadow: 0 10px 40px rgba(15,23,42,0.3);
}
.geolab-header h1 { color: white !important; font-size: 2rem; font-weight: 700; margin: 0; letter-spacing: -0.5px; }
.geolab-header p  { color: #94a3b8; font-size: 0.95rem; margin: 0.3rem 0 0 0; }

/* ---- Tarjetas ---- */
.module-card {
    background: white;
    border-radius: 12px;
    padding: 1.5rem;
    box-shadow: 0 2px 12px rgba(0,0,0,0.06);
    border: 1px solid #e2e8f0;
    animation: fadeInUp 0.6s ease-out;
    transition: box-shadow 0.3s ease, transform 0.3s ease;
    margin-bottom: 1rem;
}
.module-card:hover {
    box-shadow: 0 8px 30px rgba(0,0,0,0.1);
    transform: translateY(-2px);
}

/* ---- Métricas ---- */
[data-testid="stMetric"] {
    background: white;
    border-radius: 10px;
    padding: 1rem;
    box-shadow: 0 2px 8px rgba(0,0,0,0.05);
    border-left: 4px solid #0f172a;
    animation: slideInLeft 0.5s ease-out;
    transition: transform 0.2s ease;
}
[data-testid="stMetric"]:hover { transform: scale(1.02); }

/* ---- Botones ---- */
.stButton>button {
    background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 100%);
    color: white; border: none; border-radius: 8px;
    padding: 0.6rem 1.5rem; font-weight: 600; font-size: 0.9rem;
    transition: all 0.3s ease;
    box-shadow: 0 4px 15px rgba(15,23,42,0.25);
}
.stButton>button:hover {
    transform: translateY(-2px);
    box-shadow: 0 6px 20px rgba(15,23,42,0.35);
    background: linear-gradient(135deg, #1e3a5f 0%, #0f172a 100%);
}

/* ---- Sidebar ---- */
[data-testid="stSidebar"] { background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%); }
[data-testid="stSidebar"] * { color: #e2e8f0 !important; }

/* ---- Badge resultado ---- */
.result-badge {
    display: inline-block;
    background: linear-gradient(135deg, #059669, #10b981);
    color: white; padding: 0.4rem 1rem; border-radius: 20px;
    font-weight: 600; font-size: 0.95rem;
    animation: pulse 2s ease-in-out infinite;
}

/* ---- Alertas ---- */
.stAlert { animation: fadeInUp 0.4s ease-out; border-radius: 8px; }

/* ---- Separador ---- */
hr { border: none; height: 1px; background: linear-gradient(90deg, transparent, #cbd5e1, transparent); margin: 1.5rem 0; }
</style>
""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════
#  SESSION STATE – persistencia entre módulos
# ═══════════════════════════════════════════════
if "resultados" not in st.session_state:
    st.session_state.resultados = {}
if "graficas" not in st.session_state:
    st.session_state.graficas = {}

# ═══════════════════════════════════════════════
#  FUNCIONES AUXILIARES
# ═══════════════════════════════════════════════

def clasificar_sucs(g_pct, s_pct, f_pct, ll, ip,
                    cu=None, cc=None, es_np=False):
    """Clasificación SUCS según ASTM D2487."""
    if es_np:
        ip, ll = 0, 0

    if f_pct < 50:  # Suelos gruesos
        if g_pct > s_pct:
            pref, base, cu_min = "G", "Grava", 4
        else:
            pref, base, cu_min = "S", "Arena", 6

        if f_pct <= 5:
            if cu is not None and cc is not None:
                if cu >= cu_min and 1 <= cc <= 3:
                    return f"{pref}W", f"{base} bien graduada"
                return f"{pref}P", f"{base} mal graduada"
            return f"{pref}P", f"{base} (sin Cu/Cc)"

        elif f_pct >= 12:
            a = 0.73 * (ll - 20)
            if ip > 7 and ip >= a:
                return f"{pref}C", f"{base} arcillosa"
            return f"{pref}M", f"{base} limosa"

        else:  # 5 < finos < 12 → doble símbolo
            a = 0.73 * (ll - 20)
            sf = "C" if (ip > 7 and ip >= a) else "M"
            if cu is not None and cc is not None:
                sg = "W" if (cu >= cu_min and 1 <= cc <= 3) else "P"
            else:
                sg = "P"
            return f"{pref}{sg}-{pref}{sf}", f"{base} con clasificación dual"

    else:  # Suelos finos (≥ 50 %)
        a = 0.73 * (ll - 20)
        if ll < 50:
            if ip >= a and ip > 7:
                return "CL", "Arcilla inorgánica de baja plasticidad"
            if ip < 4 or ip < a:
                return "ML", "Limo inorgánico de baja plasticidad"
            return "CL-ML", "Arcilla limosa de baja plasticidad"
        else:
            if ip >= a:
                return "CH", "Arcilla inorgánica de alta plasticidad"
            return "MH", "Limo inorgánico de alta plasticidad"


def clasificar_aashto(p200, p40, p10, ll, ip):
    """Clasificación AASHTO M 145 con Índice de Grupo."""
    gi = max(0, (p200 - 35) * (0.2 + 0.005 * max(0, ll - 40))) + \
         max(0, 0.01 * (p200 - 15) * max(0, ip - 10))
    gi = round(max(0, gi))

    if p200 <= 35:
        if p10 <= 50 and p40 <= 30 and ip <= 6:
            return "A-1-a", gi, "Fragmentos de roca, grava y arena"
        if p40 <= 50 and ip <= 6:
            return "A-1-b", gi, "Arena gruesa"
        if p40 > 50 and ip <= 1:
            return "A-3", gi, "Arena fina"
        if ll <= 40 and ip <= 10:
            return "A-2-4", gi, "Grava y arena limosa"
        if ll > 40 and ip <= 10:
            return "A-2-5", gi, "Grava y arena limosa"
        if ll <= 40 and ip > 10:
            return "A-2-6", gi, "Grava y arena arcillosa"
        if ll > 40 and ip > 10:
            return "A-2-7", gi, "Grava y arena arcillosa"
    else:
        if ll <= 40 and ip <= 10:
            return "A-4", gi, "Suelo limoso"
        if ll > 40 and ip <= 10:
            return "A-5", gi, "Suelo limoso"
        if ll <= 40 and ip > 10:
            return "A-6", gi, "Suelo arcilloso"
        if ll > 40 and ip > 10:
            if ip <= (ll - 30):
                return "A-7-5", gi, "Suelo arcilloso"
            return "A-7-6", gi, "Suelo arcilloso"
    return "A-4", gi, "Suelo limoso"


def guardar_grafica(fig, nombre):
    """Guarda la figura en session_state como bytes PNG."""
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, bbox_inches="tight", facecolor="white")
    buf.seek(0)
    st.session_state.graficas[nombre] = buf.getvalue()
    return buf


def estilo_grafica(ax, titulo, xlabel, ylabel):
    """Estilo consistente para todas las gráficas."""
    ax.set_title(titulo, fontsize=11, fontweight="bold", color="#0f172a", pad=12)
    ax.set_xlabel(xlabel, fontsize=9, color="#374151")
    ax.set_ylabel(ylabel, fontsize=9, color="#374151")
    ax.tick_params(labelsize=8, colors="#6b7280")
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color("#d1d5db")
    ax.grid(True, alpha=0.3, linestyle="--")


# ═══════════════════════════════════════════════
#  HEADER ANIMADO
# ═══════════════════════════════════════════════
st.markdown("""
<div class="geolab-header">
    <h1>⚙️ GeoLab Suite</h1>
    <p>Sistema Automatizado de Procesamiento Geotécnico &nbsp;│&nbsp; ASTM • NTP • AASHTO M 145</p>
</div>
""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════
#  SIDEBAR
# ═══════════════════════════════════════════════
with st.sidebar:
    st.markdown("## 📋 Módulos de Ensayo")
    modulo = st.selectbox(
        "Seleccione un módulo:",
        [
            "🏠 Inicio",
            "1. Contenido de Humedad",
            "2. Granulometría por Tamizado",
            "3. Límites de Atterberg + Clasificación",
            "4. Gravedad Específica (Gs)",
            "5. Compactación Proctor",
            "6. Ensayo CBR",
            "7. Corte Directo",
            "8. Compresión No Confinada",
            "9. Consolidación Unidimensional",
            "10. Densidad de Campo (Cono de Arena)",
            "11. Exportar Dossier Técnico (PDF)",
        ],
        label_visibility="collapsed",
    )
    st.markdown("---")
    st.markdown("##### 📊 Datos Almacenados")
    st.caption(f"✅ {len(st.session_state.resultados)} ensayo(s) procesado(s)")
    st.caption(f"📈 {len(st.session_state.graficas)} gráfica(s) generada(s)")
    if st.button("🗑️ Limpiar todo", key="clear"):
        st.session_state.resultados.clear()
        st.session_state.graficas.clear()
        st.rerun()
    st.markdown("---")
    st.caption("GeoLab Suite v2.0 — 2026")


# ╔══════════════════════════════════════════════╗
# ║  🏠  PÁGINA DE INICIO                        ║
# ╚══════════════════════════════════════════════╝
if modulo == "🏠 Inicio":
    st.markdown("""
    <div class="module-card">
        <h3>Bienvenido a GeoLab Suite</h3>
        <p>Plataforma integral para el procesamiento automatizado de ensayos de laboratorio
        de <strong>Mecánica de Suelos</strong>, diseñada bajo estricto cumplimiento normativo.</p>
    </div>
    """, unsafe_allow_html=True)

    cols = st.columns(5)
    iconos   = ["🧪", "📐", "🏗️", "📊", "📄"]
    titulos  = ["Índice", "Clasificación", "Resistencia", "Deformación", "Reportes"]
    descrips = [
        "Humedad, Gs, Granulometría",
        "SUCS, AASHTO, Atterberg",
        "Corte, CBR, Compresión",
        "Consolidación, Proctor",
        "Dossier PDF profesional",
    ]
    for i, col in enumerate(cols):
        with col:
            st.markdown(f"""
            <div class="module-card" style="text-align:center;min-height:150px;">
                <div style="font-size:2.2rem;">{iconos[i]}</div>
                <strong>{titulos[i]}</strong><br>
                <small style="color:#6b7280;">{descrips[i]}</small>
            </div>
            """, unsafe_allow_html=True)


# ╔══════════════════════════════════════════════╗
# ║  1  CONTENIDO DE HUMEDAD                     ║
# ╚══════════════════════════════════════════════╝
elif modulo == "1. Contenido de Humedad":
    st.markdown("### 🧪 Contenido de Humedad Natural")
    st.caption("ASTM D2216  /  NTP 339.127")
    st.markdown("---")

    n_muestras = st.slider("Número de especímenes", 1, 6, 3)
    datos_h = []
    cols = st.columns(min(n_muestras, 3))

    for i in range(n_muestras):
        with cols[i % 3]:
            st.markdown(f"**Espécimen {i+1}**")
            mid  = st.text_input("ID", f"M-{i+1}", key=f"h_id_{i}")
            mc   = st.number_input("Masa recipiente (g)", value=25.40, key=f"h_mc_{i}")
            mcms = st.number_input("Recip. + suelo húmedo (g)", value=145.80 + i*5, key=f"h_mcms_{i}")
            mcds = st.number_input("Recip. + suelo seco (g)", value=128.10 + i*4, key=f"h_mcds_{i}")
            datos_h.append(dict(id=mid, mc=mc, mcms=mcms, mcds=mcds))

    if st.button("🔬 Calcular Humedad", type="primary"):
        res_h, errores = [], False
        for d in datos_h:
            if d["mc"] <= 0 or d["mcms"] <= 0 or d["mcds"] <= 0:
                st.error(f"❌ {d['id']}: masas deben ser > 0"); errores = True
            elif d["mcms"] < d["mcds"]:
                st.error(f"❌ {d['id']}: peso húmedo < peso seco"); errores = True
            elif d["mcds"] <= d["mc"]:
                st.error(f"❌ {d['id']}: peso seco ≤ recipiente"); errores = True
            else:
                mw = d["mcms"] - d["mcds"]
                ms = d["mcds"] - d["mc"]
                w  = (mw / ms) * 100.0
                res_h.append({"Espécimen": d["id"], "Mw (g)": round(mw,2),
                              "Ms (g)": round(ms,2), "w (%)": round(w,2)})

        if not errores and res_h:
            st.success("✅ Cálculo exitoso")
            st.dataframe(pd.DataFrame(res_h), use_container_width=True, hide_index=True)
            w_prom = np.mean([r["w (%)"] for r in res_h])
            w_desv = np.std([r["w (%)"] for r in res_h]) if len(res_h) > 1 else 0.0
            c1, c2, c3 = st.columns(3)
            c1.metric("Humedad Promedio", f"{w_prom:.2f} %")
            c2.metric("Desviación Estándar", f"{w_desv:.2f} %")
            c3.metric("N° Especímenes", str(len(res_h)))

            st.session_state.resultados["humedad"] = dict(
                promedio=round(w_prom, 2), desviacion=round(w_desv, 2), datos=res_h)

            if len(res_h) > 1:
                fig, ax = plt.subplots(figsize=(6, 3))
                nombres = [r["Espécimen"] for r in res_h]
                valores = [r["w (%)"] for r in res_h]
                bars = ax.bar(nombres, valores, color="#1e3a5f", width=0.5,
                              edgecolor="white", linewidth=0.5)
                ax.axhline(y=w_prom, color="#ef4444", ls="--", lw=1,
                           label=f"Promedio: {w_prom:.2f}%")
                for b, v in zip(bars, valores):
                    ax.text(b.get_x() + b.get_width()/2, b.get_height() + 0.3,
                            f"{v:.1f}%", ha="center", va="bottom", fontsize=8, fontweight="bold")
                estilo_grafica(ax, "Contenido de Humedad por Espécimen", "Espécimen", "Humedad (%)")
                ax.legend(fontsize=8)
                st.pyplot(fig)
                guardar_grafica(fig, "humedad")


# ╔══════════════════════════════════════════════╗
# ║  2  GRANULOMETRÍA                             ║
# ╚══════════════════════════════════════════════╝
elif modulo == "2. Granulometría por Tamizado":
    st.markdown("### 📐 Análisis Granulométrico por Tamizado")
    st.caption("ASTM D6913 / D422  —  NTP 339.128")
    st.markdown("---")

    col1, col2 = st.columns([1, 1.2])
    with col1:
        m2_id = st.text_input("ID Muestra", "C-1")
        peso_total = st.number_input("Peso seco total inicial (g)", value=1000.0, min_value=1.0)

        st.markdown("#### Pesos Retenidos por Tamiz")
        df_tamices = st.data_editor(
            pd.DataFrame([
                ["3\"",75.0,0.0],["2\"",50.0,0.0],["1 1/2\"",37.5,45.0],
                ["1\"",25.0,80.0],["3/4\"",19.0,110.0],["3/8\"",9.5,140.0],
                ["N° 4",4.75,125.0],["N° 10",2.0,150.0],["N° 20",0.85,130.0],
                ["N° 40",0.425,95.0],["N° 60",0.25,60.0],["N° 100",0.15,35.0],
                ["N° 200",0.075,18.0],
            ], columns=["Tamiz","Abertura (mm)","Peso Retenido (g)"]),
            num_rows="fixed", use_container_width=True)

    with col2:
        if st.button("📊 Procesar Granulometría", type="primary"):
            aberturas = df_tamices["Abertura (mm)"].tolist()
            pesos_ret = df_tamices["Peso Retenido (g)"].tolist()
            suma_ret  = sum(pesos_ret)

            if suma_ret > peso_total * 1.05:
                st.error(f"Suma de retenidos ({suma_ret:.1f} g) excede el peso inicial.")
            else:
                acum, pct_rp, pct_ra, pct_pasa = 0.0, [], [], []
                for p in pesos_ret:
                    pr = (p / peso_total) * 100
                    acum += pr
                    pct_rp.append(round(pr,2))
                    pct_ra.append(round(acum,2))
                    pct_pasa.append(round(max(0, 100 - acum), 2))

                df_res = df_tamices.copy()
                df_res["% Ret. Parcial"] = pct_rp
                df_res["% Ret. Acum."]   = pct_ra
                df_res["% Pasa"]         = pct_pasa
                st.dataframe(df_res, use_container_width=True, hide_index=True)

                p4, p10 = pct_pasa[6], pct_pasa[7]
                p40, p200 = pct_pasa[9], pct_pasa[12]
                grava = round(100 - p4, 2)
                arena = round(p4 - p200, 2)
                finos = round(p200, 2)

                c1, c2, c3 = st.columns(3)
                c1.metric("🪨 Grava (>4.75 mm)", f"{grava} %")
                c2.metric("🏖️ Arena", f"{arena} %")
                c3.metric("💨 Finos (<0.075 mm)", f"{finos} %")

                # Coeficientes D10, D30, D60
                try:
                    pa = np.array(pct_pasa); ab = np.array(aberturas)
                    mask = np.diff(pa, prepend=101) < 0
                    if mask.sum() >= 2:
                        fi = interp1d(pa[mask], np.log10(ab[mask]),
                                      fill_value="extrapolate")
                        d10 = 10**float(fi(10)) if pa[mask].min()<10<pa[mask].max() else None
                        d30 = 10**float(fi(30)) if pa[mask].min()<30<pa[mask].max() else None
                        d60 = 10**float(fi(60)) if pa[mask].min()<60<pa[mask].max() else None
                        cc1, cc2, cc3 = st.columns(3)
                        if d10: cc1.metric("D₁₀", f"{d10:.3f} mm")
                        if d30: cc2.metric("D₃₀", f"{d30:.3f} mm")
                        if d60: cc3.metric("D₆₀", f"{d60:.3f} mm")
                        if d10 and d60 and d10 > 0:
                            cu_v = d60/d10
                            cc_v = (d30**2)/(d10*d60) if d30 else None
                            cc4, cc5 = st.columns(2)
                            cc4.metric("Cu (Uniformidad)", f"{cu_v:.2f}")
                            if cc_v: cc5.metric("Cc (Curvatura)", f"{cc_v:.2f}")
                except Exception:
                    pass

                # Curva granulométrica
                fig, ax = plt.subplots(figsize=(7, 4))
                ax.semilogx(aberturas, pct_pasa, "o-", color="#0f172a", lw=2,
                            markersize=5, markerfacecolor="#3b82f6",
                            markeredgecolor="#0f172a", mew=1)
                ax.axhline(y=p4,  color="#ef4444", ls=":", alpha=.5, lw=.8)
                ax.axhline(y=p200, color="#f59e0b", ls=":", alpha=.5, lw=.8)
                ax.axvline(x=4.75,  color="#ef4444", ls=":", alpha=.5, lw=.8)
                ax.axvline(x=0.075, color="#f59e0b", ls=":", alpha=.5, lw=.8)
                ax.text(50, p4+2,  f"Pasa N°4: {p4}%",   fontsize=7, color="#ef4444")
                ax.text(50, p200+2, f"Pasa N°200: {p200}%", fontsize=7, color="#f59e0b")
                ax.fill_between(aberturas, pct_pasa, alpha=0.08, color="#0f172a")
                ax.invert_xaxis(); ax.set_xlim(100, 0.01); ax.set_ylim(0, 105)
                estilo_grafica(ax, f"Curva Granulométrica — {m2_id}", "Abertura (mm)", "% que Pasa")
                ax.grid(True, which="both", alpha=0.2)
                fig.tight_layout()
                st.pyplot(fig)
                guardar_grafica(fig, "granulometria")

                st.session_state.resultados["granulometria"] = dict(
                    id=m2_id, grava=grava, arena=arena, finos=finos,
                    p4=p4, p10=p10, p40=p40, p200=p200)
                st.success("✅ Datos almacenados para clasificación y reporte PDF.")


# ╔══════════════════════════════════════════════╗
# ║  3  ATTERBERG + CLASIFICACIÓN                ║
# ╚══════════════════════════════════════════════╝
elif modulo == "3. Límites de Atterberg + Clasificación":
    st.markdown("### 🏷️ Límites de Atterberg y Clasificación de Suelos")
    st.caption("ASTM D4318  /  NTP 339.129  —  SUCS (D2487)  —  AASHTO M 145")
    st.markdown("---")

    tab1, tab2 = st.tabs(["📋 Datos de Ensayo", "📊 Clasificación"])

    with tab1:
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("#### Límite Líquido (Copa de Casagrande)")
            st.caption("Ingrese al menos 3 puntos (N° golpes vs. humedad)")
            df_ll = st.data_editor(
                pd.DataFrame({"N° Golpes": [35,28,22,16],
                               "Humedad (%)": [38.2,40.5,43.1,46.8]}),
                num_rows="dynamic", key="ll_data")

        with col2:
            st.markdown("#### Límite Plástico")
            lp1 = st.number_input("LP Espécimen 1 (%)", value=22.1)
            lp2 = st.number_input("LP Espécimen 2 (%)", value=21.8)
            lp3 = st.number_input("LP Espécimen 3 (%)", value=22.4)
            es_np = st.checkbox("Suelo No Plástico (NP)")

        st.markdown("#### Datos Granulométricos para Clasificación")
        gc1, gc2, gc3 = st.columns(3)
        g_val  = gc1.number_input("% Grava", value=12.0)
        a_val  = gc2.number_input("% Arena", value=30.0)
        f_val  = gc3.number_input("% Finos (<N°200)", value=58.0)
        gc4, gc5 = st.columns(2)
        p10_v  = gc4.number_input("% Pasa N°10", value=82.0)
        p40_v  = gc5.number_input("% Pasa N°40", value=68.0)

    with tab2:
        if st.button("🔬 Calcular y Clasificar", type="primary"):
            golpes    = df_ll["N° Golpes"].dropna().values.astype(float)
            humedades = df_ll["Humedad (%)"].dropna().values.astype(float)

            if len(golpes) < 2:
                st.error("Se necesitan al menos 2 puntos para el LL.")
            else:
                coef = np.polyfit(np.log10(golpes), humedades, 1)
                ll = round(np.polyval(coef, np.log10(25)), 1)
                lp = round(np.mean([lp1,lp2,lp3]), 1) if not es_np else 0
                ip = round(ll - lp, 1) if not es_np else 0

                c1, c2, c3 = st.columns(3)
                c1.metric("Límite Líquido (LL)", f"{ll} %")
                c2.metric("Límite Plástico (LP)", f"{lp} %" if not es_np else "NP")
                c3.metric("Índice de Plasticidad (IP)", f"{ip} %" if not es_np else "NP")

                # —— Gráficas ——
                fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))

                # Gráfica de flujo
                ax1.semilogx(golpes, humedades, "o", color="#3b82f6", ms=8,
                             mec="#0f172a", mew=1, zorder=5)
                xf = np.linspace(10, 50, 100)
                ax1.semilogx(xf, np.polyval(coef, np.log10(xf)), "-",
                             color="#0f172a", lw=1.5)
                ax1.axvline(x=25, color="#ef4444", ls="--", lw=1, alpha=.7)
                ax1.plot(25, ll, "s", color="#ef4444", ms=10, zorder=6)
                ax1.annotate(f"LL = {ll}%", xy=(25, ll), xytext=(30, ll+2),
                             fontsize=9, fontweight="bold", color="#ef4444",
                             arrowprops=dict(arrowstyle="->", color="#ef4444", lw=1))
                estilo_grafica(ax1, "Gráfica de Flujo (Casagrande)",
                               "N° de Golpes", "Humedad (%)")
                ax1.set_xlim(10, 50)

                # Carta de plasticidad
                llr = np.linspace(0, 110, 200)
                ax2.plot(llr, np.clip(0.73*(llr-20), 0, None), "r-",
                         lw=1.5, label="Línea A")
                ax2.plot(llr, np.clip(0.9*(llr-8), 0, None), "b--",
                         lw=1, alpha=.6, label="Línea U")
                ax2.axvline(x=50, color="gray", ls=":", alpha=.5)
                ax2.axhline(y=4, color="gray", ls=":", alpha=.3)
                ax2.axhline(y=7, color="gray", ls=":", alpha=.3)
                ax2.text(30, 20, "CL", fontsize=9, color="#991b1b", fontweight="bold")
                ax2.text(30, 5,  "ML", fontsize=9, color="#1e40af", fontweight="bold")
                ax2.text(70, 40, "CH", fontsize=9, color="#991b1b", fontweight="bold")
                ax2.text(70, 15, "MH", fontsize=9, color="#1e40af", fontweight="bold")
                ax2.plot(ll, ip, "D", color="#16a34a", ms=12, mec="#0f172a", mew=1.5,
                         zorder=10, label=f"Suelo ({ll}, {ip})")
                estilo_grafica(ax2, "Carta de Plasticidad de Casagrande",
                               "Límite Líquido (%)", "Índice de Plasticidad (%)")
                ax2.set_xlim(0, 110); ax2.set_ylim(0, 60)
                ax2.legend(fontsize=8, loc="upper left")
                fig.tight_layout()
                st.pyplot(fig)
                guardar_grafica(fig, "atterberg")

                st.markdown("---")
                st.markdown("#### 🏷️ Clasificación del Suelo")
                sucs_sym, sucs_desc = clasificar_sucs(g_val, a_val, f_val, ll, ip, es_np=es_np)
                aashto_sym, gi, aashto_desc = clasificar_aashto(f_val, p40_v, p10_v, ll, ip)

                cs, ca = st.columns(2)
                with cs:
                    st.markdown(f"""
                    <div class="module-card" style="border-left:4px solid #3b82f6;">
                        <h4>🔷 SUCS (ASTM D2487)</h4>
                        <div class="result-badge">{sucs_sym}</div>
                        <p style="margin-top:.5rem;color:#6b7280;">{sucs_desc}</p>
                    </div>""", unsafe_allow_html=True)
                with ca:
                    st.markdown(f"""
                    <div class="module-card" style="border-left:4px solid #f59e0b;">
                        <h4>🔶 AASHTO M 145</h4>
                        <div class="result-badge">{aashto_sym} ({gi})</div>
                        <p style="margin-top:.5rem;color:#6b7280;">{aashto_desc}</p>
                    </div>""", unsafe_allow_html=True)

                st.session_state.resultados["atterberg"] = dict(
                    LL=ll, LP=lp, IP=ip,
                    SUCS=sucs_sym, SUCS_desc=sucs_desc,
                    AASHTO=aashto_sym, GI=gi, AASHTO_desc=aashto_desc)


# ╔══════════════════════════════════════════════╗
# ║  4  GRAVEDAD ESPECÍFICA                      ║
# ╚══════════════════════════════════════════════╝
elif modulo == "4. Gravedad Específica (Gs)":
    st.markdown("### ⚖️ Gravedad Específica de Sólidos (Gs)")
    st.caption("ASTM D854  /  NTP 339.131")
    st.markdown("---")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("#### Datos del Picnómetro")
        ms_gs  = st.number_input("Masa de suelo seco – Ms (g)", value=50.00, min_value=0.01)
        mfw    = st.number_input("Masa picnómetro + agua – Mfw (g)", value=645.20)
        mfws   = st.number_input("Masa picnómetro + agua + suelo – Mfws (g)", value=676.80)
        temp   = st.number_input("Temperatura del ensayo (°C)", value=20.0, min_value=4.0, max_value=40.0)

    with col2:
        if st.button("⚖️ Calcular Gs", type="primary"):
            rho_w = {15:.99913,16:.99897,17:.99880,18:.99862,19:.99843,
                     20:.99823,21:.99802,22:.99780,23:.99756,24:.99732,
                     25:.99707,26:.99681,27:.99654,28:.99626,29:.99597,30:.99567}
            K = rho_w.get(int(round(temp)), 0.99823) / 0.99823
            Gs_T  = ms_gs / (ms_gs + mfw - mfws)
            Gs_20 = Gs_T * K

            if 1.5 < Gs_20 < 4.0:
                st.success("✅ Resultado válido")
                c1, c2, c3 = st.columns(3)
                c1.metric("Gs a T° ensayo", f"{Gs_T:.3f}")
                c2.metric("Gs corregido 20 °C", f"{Gs_20:.3f}")
                c3.metric("Factor K", f"{K:.5f}")
                if 2.60 <= Gs_20 <= 2.75:
                    st.info("🟢 Rango típico para suelos minerales comunes")
                elif Gs_20 < 2.60:
                    st.warning("🟡 Valor bajo — posible materia orgánica")
                else:
                    st.warning("🟠 Valor alto — posibles minerales pesados")
                st.session_state.resultados["Gs"] = dict(Gs=round(Gs_20,3), temp=temp)
            else:
                st.error(f"Gs = {Gs_20:.3f} fuera de rango (1.5–4.0). Verificar datos.")


# ╔══════════════════════════════════════════════╗
# ║  5  COMPACTACIÓN PROCTOR                      ║
# ╚══════════════════════════════════════════════╝
elif modulo == "5. Compactación Proctor":
    st.markdown("### 🔨 Ensayo de Compactación Proctor")
    st.caption("ASTM D698 (Estándar) / D1557 (Modificado)  —  NTP 339.141 / 339.142")
    st.markdown("---")

    tipo_proctor = st.radio("Tipo de Ensayo:", ["Proctor Estándar","Proctor Modificado"], horizontal=True)
    col1, col2 = st.columns([1, 1.2])

    with col1:
        st.markdown("#### Datos de Compactación (mín. 4 puntos)")
        df_p = st.data_editor(
            pd.DataFrame({"Humedad w (%)": [8.0,10.5,12.8,15.2,17.5],
                           "Densidad Húmeda γ (g/cm³)": [1.72,1.85,1.95,1.92,1.84]}),
            num_rows="dynamic", key="proctor_data")
        gs_p = st.number_input("Gs (para curva ZAV)", value=2.65, min_value=2.0, max_value=3.5)

    with col2:
        if st.button("📈 Procesar Compactación", type="primary"):
            w  = df_p["Humedad w (%)"].dropna().values.astype(float)
            gh = df_p["Densidad Húmeda γ (g/cm³)"].dropna().values.astype(float)
            if len(w) < 4:
                st.error("Se requieren al menos 4 puntos.")
            else:
                gd = gh / (1 + w / 100)
                coefs = np.polyfit(w, gd, 2)
                omc = -coefs[1] / (2 * coefs[0])
                mdd = np.polyval(coefs, omc)

                st.success("✅ Compactación procesada")
                c1, c2, c3 = st.columns(3)
                c1.metric("MDD (Densidad Seca Máx.)", f"{mdd:.3f} g/cm³")
                c2.metric("OMC (Humedad Óptima)", f"{omc:.1f} %")
                c3.metric("Tipo", tipo_proctor)

                wf = np.linspace(w.min()-1, w.max()+1, 200)
                gdf = np.polyval(coefs, wf)
                wz = np.linspace(w.min()-2, w.max()+3, 100)
                gd_zav = (gs_p * 1.0) / (1 + gs_p * wz / 100)

                fig, ax = plt.subplots(figsize=(7, 4.5))
                ax.plot(w, gd, "o", color="#3b82f6", ms=9, mec="#0f172a", mew=1, zorder=5,
                        label="Datos experimentales")
                ax.plot(wf, gdf, "-", color="#0f172a", lw=2, label="Curva ajustada")
                ax.plot(omc, mdd, "*", color="#ef4444", ms=18, mec="#0f172a", mew=1, zorder=10,
                        label=f"MDD={mdd:.3f}, OMC={omc:.1f}%")
                ax.plot(wz, gd_zav, "--", color="#8b5cf6", lw=1.2, alpha=.7, label="ZAV (S=100%)")
                ax.axvline(x=omc, color="#ef4444", ls=":", alpha=.3)
                ax.axhline(y=mdd, color="#ef4444", ls=":", alpha=.3)
                estilo_grafica(ax, f"Curva de Compactación — {tipo_proctor}",
                               "Contenido de Humedad (%)", "Densidad Seca (g/cm³)")
                ax.legend(fontsize=8, loc="lower right")
                fig.tight_layout()
                st.pyplot(fig)
                guardar_grafica(fig, "proctor")
                st.session_state.resultados["proctor"] = dict(
                    MDD=round(mdd,3), OMC=round(omc,1), tipo=tipo_proctor)


# ╔══════════════════════════════════════════════╗
# ║  6  ENSAYO CBR                                ║
# ╚══════════════════════════════════════════════╝
elif modulo == "6. Ensayo CBR":
    st.markdown("### 🛣️ Ensayo CBR (California Bearing Ratio)")
    st.caption("ASTM D1883  /  NTP 339.145")
    st.markdown("---")

    col1, col2 = st.columns([1, 1.2])
    penetraciones = [0.025,0.050,0.075,0.100,0.150,0.200,0.300,0.400,0.500]
    defaults = {56:[45,120,230,350,520,670,880,1020,1120],
                25:[30,80,155,240,365,480,640,760,850],
                10:[15,45,90,145,225,300,410,500,570]}
    cargas = {}

    with col1:
        st.markdown("#### Datos Penetración — Carga")
        tabs_cbr = st.tabs(["56 Golpes","25 Golpes","10 Golpes"])
        for tab, g in zip(tabs_cbr, [56,25,10]):
            with tab:
                cargas[g] = st.data_editor(
                    pd.DataFrame({"Penetración (pulg)": penetraciones,
                                  "Carga (lb)": defaults[g]}),
                    num_rows="fixed", key=f"cbr_{g}")

    with col2:
        if st.button("📊 Calcular CBR", type="primary"):
            patron_01, patron_02 = 3000, 4500
            res_cbr = {}
            fig, ax = plt.subplots(figsize=(7, 4.5))
            colores = {56:"#0f172a", 25:"#3b82f6", 10:"#8b5cf6"}

            for g in [56,25,10]:
                cd = cargas[g]["Carga (lb)"].values.astype(float)
                pd_ = cargas[g]["Penetración (pulg)"].values.astype(float)
                fi = interp1d(pd_, cd, fill_value="extrapolate")
                c01 = float(fi(0.1)); c02 = float(fi(0.2))
                cbr01 = (c01/patron_01)*100; cbr02 = (c02/patron_02)*100
                cbr_f = max(cbr01, cbr02)
                res_cbr[g] = dict(CBR_01=round(cbr01,1), CBR_02=round(cbr02,1), CBR=round(cbr_f,1))
                ax.plot(pd_, cd, "o-", color=colores[g], lw=1.5, ms=5,
                        label=f"{g} golpes (CBR={cbr_f:.1f}%)")

            estilo_grafica(ax, "Curvas Carga vs Penetración — CBR",
                           "Penetración (pulg)", "Carga (lb)")
            ax.legend(fontsize=8); fig.tight_layout()
            st.pyplot(fig)
            guardar_grafica(fig, "cbr")

            st.markdown("#### Resultados CBR")
            st.dataframe(pd.DataFrame([
                {"Molde": f"{g} golpes", "CBR 0.1\"": f"{v['CBR_01']}%",
                 "CBR 0.2\"": f"{v['CBR_02']}%", "CBR Diseño": f"{v['CBR']}%"}
                for g, v in res_cbr.items()
            ]), use_container_width=True, hide_index=True)

            cbr95 = res_cbr[56]["CBR"]
            if cbr95 < 3:   cal = "Muy pobre — No apto como subrasante"
            elif cbr95 < 7: cal = "Pobre a regular — Subrasante débil"
            elif cbr95 < 20: cal = "Regular — Subrasante aceptable"
            elif cbr95 < 50: cal = "Bueno — Apto como sub-base"
            else:            cal = "Excelente — Apto como base granular"
            st.info(f"**Calificación (56 golpes):** {cal}")
            st.session_state.resultados["cbr"] = res_cbr


# ╔══════════════════════════════════════════════╗
# ║  7  CORTE DIRECTO                             ║
# ╚══════════════════════════════════════════════╝
elif modulo == "7. Corte Directo":
    st.markdown("### ✂️ Ensayo de Corte Directo")
    st.caption("ASTM D3080  /  NTP 339.171")
    st.markdown("---")

    col1, col2 = st.columns([1, 1.2])
    with col1:
        tipo_cd = st.radio("Tipo:", ["Consolidado Drenado (CD)","No Consolidado No Drenado (UU)"], horizontal=True)
        area_cd = st.number_input("Área de la muestra (cm²)", value=36.0, min_value=1.0)
        df_cd = st.data_editor(
            pd.DataFrame({"Espécimen": ["E-1","E-2","E-3"],
                           "Esfuerzo Normal σn (kg/cm²)": [0.5,1.0,2.0],
                           "Fuerza Cortante Máx (kg)": [12.5,21.8,38.6]}),
            num_rows="dynamic", key="cd_data")

    with col2:
        if st.button("📐 Calcular Parámetros de Resistencia", type="primary"):
            sn = df_cd["Esfuerzo Normal σn (kg/cm²)"].dropna().values.astype(float)
            fc = df_cd["Fuerza Cortante Máx (kg)"].dropna().values.astype(float)
            tau = fc / area_cd
            if len(sn) < 2:
                st.error("Se necesitan al menos 2 especímenes.")
            else:
                coefs = np.polyfit(sn, tau, 1)
                tan_phi = coefs[0]; c = max(0, coefs[1])
                phi = np.degrees(np.arctan(tan_phi))
                st.success("✅ Parámetros de Mohr-Coulomb calculados")
                c1,c2,c3 = st.columns(3)
                c1.metric("Cohesión (c)", f"{c:.3f} kg/cm²")
                c2.metric("Ángulo de Fricción (φ)", f"{phi:.1f}°")
                c3.metric("tan(φ)", f"{tan_phi:.4f}")

                fig, ax = plt.subplots(figsize=(7, 4.5))
                ax.plot(sn, tau, "o", color="#3b82f6", ms=10, mec="#0f172a", mew=1.5, zorder=5,
                        label="Datos experimentales")
                sf = np.linspace(0, sn.max()*1.3, 100)
                ax.plot(sf, c + sf*tan_phi, "-", color="#ef4444", lw=2,
                        label=f"τ = {c:.3f} + σ·tan({phi:.1f}°)")
                ax.fill_between(sf, 0, c + sf*tan_phi, alpha=.05, color="#ef4444")
                for i in range(len(sn)):
                    ax.annotate(f"({sn[i]:.1f}, {tau[i]:.3f})", xy=(sn[i], tau[i]),
                                xytext=(5,8), textcoords="offset points", fontsize=7, color="#374151")
                estilo_grafica(ax, "Envolvente de Mohr-Coulomb",
                               "Esfuerzo Normal σ (kg/cm²)", "Esfuerzo Cortante τ (kg/cm²)")
                ax.legend(fontsize=8); ax.set_xlim(0); ax.set_ylim(0)
                fig.tight_layout(); st.pyplot(fig)
                guardar_grafica(fig, "corte_directo")
                st.session_state.resultados["corte_directo"] = dict(
                    c=round(c,3), phi=round(phi,1), tipo=tipo_cd)


# ╔══════════════════════════════════════════════╗
# ║  8  COMPRESIÓN NO CONFINADA                   ║
# ╚══════════════════════════════════════════════╝
elif modulo == "8. Compresión No Confinada":
    st.markdown("### 🧱 Compresión Simple No Confinada")
    st.caption("ASTM D2166  /  NTP 339.167")
    st.markdown("---")

    col1, col2 = st.columns([1, 1.2])
    with col1:
        diam = st.number_input("Diámetro inicial (cm)", value=3.60, min_value=0.1)
        alt  = st.number_input("Altura inicial (cm)", value=7.20, min_value=0.1)
        df_comp = st.data_editor(
            pd.DataFrame({"Deformación Δ (mm)": [0,.5,1,1.5,2,2.5,3,3.5,4,5,6,7,8],
                           "Carga P (kg)": [0,2.5,5.8,10.2,15.1,19.8,23.5,25.2,24.8,22,18.5,15,12]}),
            num_rows="dynamic", key="comp_data")

    with col2:
        if st.button("🔬 Calcular Compresión", type="primary"):
            dm = df_comp["Deformación Δ (mm)"].dropna().values.astype(float)
            pk = df_comp["Carga P (kg)"].dropna().values.astype(float)
            A0 = np.pi * (diam/2)**2
            eps = dm / (alt * 10)
            Ac = A0 / (1 - eps)
            sigma = pk / Ac
            qu = np.max(sigma); idx = np.argmax(sigma)
            eps_f = eps[idx]*100; cu = qu/2

            st.success("✅ Resultado")
            c1,c2,c3 = st.columns(3)
            c1.metric("qu (Resistencia)", f"{qu:.3f} kg/cm²")
            c2.metric("cu (Cohesión No Drenada)", f"{cu:.3f} kg/cm²")
            c3.metric("ε falla", f"{eps_f:.2f} %")

            if   qu < 0.25: cons = "Muy blanda"
            elif qu < 0.50: cons = "Blanda"
            elif qu < 1.00: cons = "Media"
            elif qu < 2.00: cons = "Firme"
            elif qu < 4.00: cons = "Muy firme"
            else:           cons = "Dura"
            st.info(f"**Consistencia:** {cons}")

            fig, ax = plt.subplots(figsize=(7, 4.5))
            ax.plot(eps*100, sigma, "o-", color="#0f172a", lw=2, ms=5,
                    markerfacecolor="#3b82f6", mec="#0f172a")
            ax.plot(eps_f, qu, "*", color="#ef4444", ms=15, zorder=10,
                    label=f"qu = {qu:.3f} kg/cm² (ε = {eps_f:.2f}%)")
            ax.axhline(y=qu, color="#ef4444", ls=":", alpha=.3)
            ax.axvline(x=eps_f, color="#ef4444", ls=":", alpha=.3)
            ax.fill_between(eps*100, sigma, alpha=.08, color="#3b82f6")
            estilo_grafica(ax, "Curva Esfuerzo — Deformación",
                           "Deformación Unitaria ε (%)", "Esfuerzo σ (kg/cm²)")
            ax.legend(fontsize=8); ax.set_xlim(0); ax.set_ylim(0)
            fig.tight_layout(); st.pyplot(fig)
            guardar_grafica(fig, "compresion")
            st.session_state.resultados["compresion"] = dict(
                qu=round(qu,3), cu=round(cu,3), epsilon_falla=round(eps_f,2), consistencia=cons)


# ╔══════════════════════════════════════════════╗
# ║  9  CONSOLIDACIÓN UNIDIMENSIONAL              ║
# ╚══════════════════════════════════════════════╝
elif modulo == "9. Consolidación Unidimensional":
    st.markdown("### 📉 Consolidación Unidimensional (Edómetro)")
    st.caption("ASTM D2435  /  NTP 339.154")
    st.markdown("---")

    col1, col2 = st.columns([1, 1.2])
    with col1:
        H0 = st.number_input("Altura inicial del espécimen (mm)", value=20.0, min_value=1.0)
        e0 = st.number_input("Relación de vacíos inicial (e₀)", value=0.85, min_value=0.1, max_value=5.0)
        df_cons = st.data_editor(
            pd.DataFrame({
                "Presión σ (kg/cm²)": [0.125,0.25,0.50,1.0,2.0,4.0,8.0,4.0,1.0,0.25],
                "Deformación Δh (mm)": [0.05,0.12,0.28,0.55,1.05,1.80,2.85,2.70,2.35,2.05],
                "Fase": ["Carga"]*7 + ["Descarga"]*3
            }), num_rows="dynamic", key="cons_data")

    with col2:
        if st.button("📉 Procesar Consolidación", type="primary"):
            pres = df_cons["Presión σ (kg/cm²)"].dropna().values.astype(float)
            dh   = df_cons["Deformación Δh (mm)"].dropna().values.astype(float)
            fases = df_cons["Fase"].values
            ev  = dh / H0
            e_v = e0 - ev * (1 + e0)

            mc = np.array([f.strip().lower() == "carga" for f in fases])
            md = ~mc

            if mc.sum() >= 2:
                pc, ec = pres[mc], e_v[mc]
                Cc = -(ec[-1]-ec[-2]) / (np.log10(pc[-1]) - np.log10(pc[-2]))
            else:
                pc, ec, Cc = pres, e_v, 0

            if md.sum() >= 2:
                pd2, ed = pres[md], e_v[md]
                Cs = abs(-(ed[-1]-ed[0]) / (np.log10(pd2[-1]) - np.log10(pd2[0])))
            else:
                Cs = Cc / 5

            st.success("✅ Consolidación procesada")
            c1,c2,c3 = st.columns(3)
            c1.metric("Cc (Compresión)", f"{Cc:.4f}")
            c2.metric("Cs (Expansión)", f"{Cs:.4f}")
            c3.metric("e₀", f"{e0:.3f}")

            if   Cc < 0.2: cd = "Suelo de baja compresibilidad"
            elif Cc < 0.4: cd = "Suelo de media compresibilidad"
            else:          cd = "Suelo de alta compresibilidad"
            st.info(f"**Interpretación:** {cd}")

            fig, ax = plt.subplots(figsize=(7, 4.5))
            if mc.sum() > 0:
                ax.semilogx(pc, ec, "o-", color="#0f172a", lw=2, ms=7,
                            markerfacecolor="#3b82f6", mec="#0f172a", label="Carga")
            if md.sum() > 0:
                ax.semilogx(pd2, ed, "s--", color="#8b5cf6", lw=1.5, ms=7,
                            markerfacecolor="#c4b5fd", mec="#8b5cf6", label="Descarga")
            ax.invert_yaxis()
            estilo_grafica(ax, "Curva e — log(σ')", "Presión σ' (kg/cm²)", "Relación de Vacíos (e)")
            ax.legend(fontsize=8); ax.grid(True, which="both", alpha=.2)
            fig.tight_layout(); st.pyplot(fig)
            guardar_grafica(fig, "consolidacion")
            st.session_state.resultados["consolidacion"] = dict(
                Cc=round(Cc,4), Cs=round(Cs,4), e0=e0, compresibilidad=cd)


# ╔══════════════════════════════════════════════╗
# ║ 10  DENSIDAD DE CAMPO (CONO DE ARENA)         ║
# ╚══════════════════════════════════════════════╝
elif modulo == "10. Densidad de Campo (Cono de Arena)":
    st.markdown("### 🏜️ Densidad de Campo — Método del Cono de Arena")
    st.caption("ASTM D1556  /  NTP 339.143")
    st.markdown("---")

    col1, col2 = st.columns(2)
    with col1:
        m10_id = st.text_input("Ubicación / Punto", "Km 2+500 — Carril Derecho")
        pa_ini = st.number_input("Peso inicial frasco + arena (g)", value=6500.0)
        pa_fin = st.number_input("Peso final frasco + arena (g)", value=3200.0)
        pa_cono = st.number_input("Peso arena en el cono (g)", value=720.0)
        da     = st.number_input("Densidad arena calibrada (g/cm³)", value=1.42)
        ps_hum = st.number_input("Peso suelo húmedo extraído (g)", value=3850.0)
        w_camp = st.number_input("Humedad de campo (%)", value=12.5)
        mdd_lab = st.number_input("MDD del Proctor (g/cm³)", value=1.85)

    with col2:
        if st.button("🧮 Calcular Densidad de Campo", type="primary"):
            pa_hueco = pa_ini - pa_fin - pa_cono
            vol = pa_hueco / da
            gh_c = ps_hum / vol
            gd_c = gh_c / (1 + w_camp / 100)
            comp_rel = (gd_c / mdd_lab) * 100

            st.success("✅ Densidad de campo calculada")
            c1,c2 = st.columns(2)
            c1.metric("Densidad Húmeda Campo", f"{gh_c:.3f} g/cm³")
            c2.metric("Densidad Seca Campo", f"{gd_c:.3f} g/cm³")
            c3,c4 = st.columns(2)
            c3.metric("Volumen del Hueco", f"{vol:.1f} cm³")
            c4.metric("Arena Usada", f"{pa_hueco:.1f} g")

            st.markdown("---")
            if comp_rel >= 95:
                estado, cc = "✅ CUMPLE (≥ 95%)", "#16a34a"
            elif comp_rel >= 90:
                estado, cc = "⚠️ MARGINAL (90–95%)", "#f59e0b"
            else:
                estado, cc = "❌ NO CUMPLE (<90%)", "#ef4444"

            st.metric("Compactación Relativa", f"{comp_rel:.1f} %")
            st.markdown(f"""
            <div class="module-card" style="border-left:4px solid {cc};text-align:center;">
                <h3 style="color:{cc};">{estado}</h3>
                <p>Campo: {gd_c:.3f} g/cm³ vs MDD Lab: {mdd_lab:.3f} g/cm³</p>
            </div>""", unsafe_allow_html=True)

            fig, ax = plt.subplots(figsize=(5, 3.5))
            bars = ax.bar(["MDD Lab","Densidad Campo"], [mdd_lab, gd_c],
                          color=["#0f172a", cc], width=.4, edgecolor="white", lw=1)
            ax.axhline(y=mdd_lab*.95, color="#ef4444", ls="--", lw=1, label="95% MDD")
            for b, v in zip(bars, [mdd_lab, gd_c]):
                ax.text(b.get_x()+b.get_width()/2, b.get_height()+.01,
                        f"{v:.3f}", ha="center", va="bottom", fontsize=9, fontweight="bold")
            estilo_grafica(ax, "Comparación de Densidad", "", "Densidad Seca (g/cm³)")
            ax.legend(fontsize=8); fig.tight_layout()
            st.pyplot(fig)
            guardar_grafica(fig, "campo")
            st.session_state.resultados["campo"] = dict(
                gamma_d=round(gd_c,3), compactacion=round(comp_rel,1),
                cumple=comp_rel>=95, ubicacion=m10_id)


# ╔══════════════════════════════════════════════╗
# ║ 11  EXPORTAR DOSSIER TÉCNICO PDF              ║
# ╚══════════════════════════════════════════════╝
elif modulo == "11. Exportar Dossier Técnico (PDF)":
    st.markdown("### 📄 Generador de Informe Técnico Profesional")
    st.caption("Consolidación automática de todos los ensayos procesados")
    st.markdown("---")

    col1, col2 = st.columns(2)
    with col1:
        proj = st.text_input("Proyecto", "Estudio Geotécnico — Carretera Tramo IV")
        cliente = st.text_input("Cliente / Solicitante", "Ministerio de Transportes y Comunicaciones")
        ubic = st.text_input("Ubicación", "Km 0+000 al Km 12+500")
        resp = st.text_input("Ingeniero Responsable", "Ing. Juan Pérez, CIP 12345")
    with col2:
        fecha = st.date_input("Fecha del Informe", datetime.now())
        normas = st.multiselect("Normativas", ["ASTM","NTP","AASHTO M 145","MTC E"],
                                default=["ASTM","NTP","AASHTO M 145"])
        conclusiones = st.text_area("Conclusiones Técnicas",
            "Los ensayos de laboratorio realizados sobre las muestras representativas indican que "
            "el suelo analizado presenta características geomecánicas adecuadas para su uso como "
            "subrasante, cumpliendo con los parámetros establecidos por la normativa vigente.",
            height=120)

    # Resumen de datos disponibles
    st.markdown("#### 📋 Ensayos Disponibles para el Reporte")
    datos = st.session_state.resultados
    graf  = st.session_state.graficas
    nombres_mod = {
        "humedad":"🧪 Contenido de Humedad", "granulometria":"📐 Granulometría",
        "atterberg":"🏷️ Atterberg + Clasificación", "Gs":"⚖️ Gravedad Específica",
        "proctor":"🔨 Compactación Proctor", "cbr":"🛣️ CBR",
        "corte_directo":"✂️ Corte Directo", "compresion":"🧱 Compresión No Confinada",
        "consolidacion":"📉 Consolidación", "campo":"🏜️ Densidad de Campo",
    }
    for k, n in nombres_mod.items():
        st.markdown(f"- {'✅' if k in datos else '⬜'} {n}" +
                    ("" if k in datos else " *(sin datos)*"))

    if st.button("📥 Generar Dossier Técnico en PDF", type="primary"):
        with st.spinner("Generando informe técnico profesional..."):
            pdf_path = "Informe_Geotecnico_GeoLab.pdf"
            doc = SimpleDocTemplate(pdf_path, pagesize=letter,
                                     rightMargin=40, leftMargin=40,
                                     topMargin=36, bottomMargin=36)
            story = []
            sty = getSampleStyleSheet()
            ts = ParagraphStyle("TS", parent=sty["Heading1"], fontSize=16,
                                textColor=colors.HexColor("#0f172a"), alignment=1, spaceAfter=4)
            h2s = ParagraphStyle("H2S", parent=sty["Heading2"], fontSize=12,
                                 textColor=colors.HexColor("#0f172a"), spaceBefore=12, spaceAfter=6)
            h3s = ParagraphStyle("H3S", parent=sty["Heading3"], fontSize=10,
                                 textColor=colors.HexColor("#1e3a5f"), spaceBefore=8, spaceAfter=4)
            bs = ParagraphStyle("BS", parent=sty["Normal"], fontSize=9,
                                textColor=colors.HexColor("#374151"), spaceAfter=4, leading=13)

            # --- Portada ---
            story.append(Spacer(1, 60))
            story.append(Paragraph("INFORME TÉCNICO DE MECÁNICA DE SUELOS", ts))
            story.append(Spacer(1, 8))
            story.append(HRFlowable(width="80%", color=colors.HexColor("#0f172a"), thickness=2))
            story.append(Spacer(1, 20))

            info = [["Proyecto:", proj], ["Cliente:", cliente], ["Ubicación:", ubic],
                    ["Responsable:", resp],
                    ["Fecha:", fecha.strftime("%d de %B de %Y")],
                    ["Normativas:", ", ".join(normas)],
                    ["Software:", "GeoLab Suite v2.0"]]
            ti = Table(info, colWidths=[120, 350])
            ti.setStyle(TableStyle([
                ("FONTNAME",(0,0),(0,-1),"Helvetica-Bold"),
                ("FONTSIZE",(0,0),(-1,-1),9),
                ("TEXTCOLOR",(0,0),(-1,-1),colors.HexColor("#374151")),
                ("VALIGN",(0,0),(-1,-1),"TOP"),
                ("BOTTOMPADDING",(0,0),(-1,-1),6),
            ]))
            story.append(ti)
            story.append(PageBreak())

            # --- Resultados ---
            story.append(Paragraph("RESULTADOS DE ENSAYOS DE LABORATORIO", h2s))
            story.append(HRFlowable(width="100%", color=colors.HexColor("#e2e8f0"), thickness=1))

            if "humedad" in datos:
                h = datos["humedad"]
                story.append(Paragraph("1. Contenido de Humedad Natural (ASTM D2216)", h3s))
                story.append(Paragraph(f"Humedad promedio: <b>{h['promedio']}%</b> "
                                       f"(Desv. Est.: {h['desviacion']}%)", bs))
                if "humedad" in graf:
                    story.append(RLImage(io.BytesIO(graf["humedad"]), width=380, height=200))

            if "granulometria" in datos:
                g = datos["granulometria"]
                story.append(Paragraph("2. Análisis Granulométrico (ASTM D6913)", h3s))
                story.append(Paragraph(f"Grava: {g['grava']}%  |  Arena: {g['arena']}%  |  "
                                       f"Finos: {g['finos']}%", bs))
                if "granulometria" in graf:
                    story.append(RLImage(io.BytesIO(graf["granulometria"]), width=400, height=220))

            if "atterberg" in datos:
                a = datos["atterberg"]
                story.append(Paragraph("3. Límites de Atterberg y Clasificación (ASTM D4318)", h3s))
                story.append(Paragraph(f"LL: {a['LL']}%  |  LP: {a['LP']}%  |  IP: {a['IP']}%", bs))
                story.append(Paragraph(f"<b>SUCS:</b> {a['SUCS']} — {a['SUCS_desc']}", bs))
                story.append(Paragraph(f"<b>AASHTO:</b> {a['AASHTO']} (GI={a['GI']}) — {a['AASHTO_desc']}", bs))
                if "atterberg" in graf:
                    story.append(RLImage(io.BytesIO(graf["atterberg"]), width=480, height=180))

            if "Gs" in datos:
                story.append(Paragraph("4. Gravedad Específica (ASTM D854)", h3s))
                story.append(Paragraph(f"Gs (20°C): <b>{datos['Gs']['Gs']}</b>", bs))

            if "proctor" in datos:
                p = datos["proctor"]
                story.append(Paragraph(f"5. Compactación {p['tipo']} (ASTM D698/D1557)", h3s))
                story.append(Paragraph(f"MDD: <b>{p['MDD']} g/cm³</b>  |  OMC: <b>{p['OMC']}%</b>", bs))
                if "proctor" in graf:
                    story.append(RLImage(io.BytesIO(graf["proctor"]), width=400, height=250))

            if "cbr" in datos:
                story.append(Paragraph("6. CBR (ASTM D1883)", h3s))
                for g_key, v in datos["cbr"].items():
                    story.append(Paragraph(f"Molde {g_key} golpes — CBR: <b>{v['CBR']}%</b>", bs))
                if "cbr" in graf:
                    story.append(RLImage(io.BytesIO(graf["cbr"]), width=400, height=250))

            if "corte_directo" in datos:
                cd = datos["corte_directo"]
                story.append(Paragraph("7. Corte Directo (ASTM D3080)", h3s))
                story.append(Paragraph(f"c = <b>{cd['c']} kg/cm²</b>  |  φ = <b>{cd['phi']}°</b>", bs))
                if "corte_directo" in graf:
                    story.append(RLImage(io.BytesIO(graf["corte_directo"]), width=400, height=250))

            if "compresion" in datos:
                cp = datos["compresion"]
                story.append(Paragraph("8. Compresión No Confinada (ASTM D2166)", h3s))
                story.append(Paragraph(f"qu = <b>{cp['qu']} kg/cm²</b>  |  cu = <b>{cp['cu']} kg/cm²</b>  |  "
                                       f"{cp['consistencia']}", bs))
                if "compresion" in graf:
                    story.append(RLImage(io.BytesIO(graf["compresion"]), width=400, height=250))

            if "consolidacion" in datos:
                cn = datos["consolidacion"]
                story.append(Paragraph("9. Consolidación Unidimensional (ASTM D2435)", h3s))
                story.append(Paragraph(f"Cc = <b>{cn['Cc']}</b>  |  Cs = <b>{cn['Cs']}</b>  |  "
                                       f"{cn['compresibilidad']}", bs))
                if "consolidacion" in graf:
                    story.append(RLImage(io.BytesIO(graf["consolidacion"]), width=400, height=250))

            if "campo" in datos:
                ca = datos["campo"]
                cumple = "CUMPLE ≥95%" if ca["cumple"] else "NO CUMPLE <95%"
                story.append(Paragraph("10. Densidad de Campo (ASTM D1556)", h3s))
                story.append(Paragraph(f"γd campo = <b>{ca['gamma_d']} g/cm³</b>  |  "
                                       f"Compactación: <b>{ca['compactacion']}%</b> — {cumple}", bs))
                if "campo" in graf:
                    story.append(RLImage(io.BytesIO(graf["campo"]), width=350, height=200))

            # Conclusiones
            story.append(PageBreak())
            story.append(Paragraph("CONCLUSIONES Y RECOMENDACIONES", h2s))
            story.append(HRFlowable(width="100%", color=colors.HexColor("#e2e8f0"), thickness=1))
            story.append(Spacer(1, 8))
            story.append(Paragraph(conclusiones, bs))
            story.append(Spacer(1, 40))
            story.append(Paragraph("_" * 45, bs))
            story.append(Paragraph(resp, bs))
            story.append(Paragraph(f"Fecha: {fecha.strftime('%d/%m/%Y')}", bs))

            doc.build(story)

        st.success("✅ ¡Informe técnico generado exitosamente!")
        st.balloons()
        with open(pdf_path, "rb") as pf:
            st.download_button("📥 Descargar Informe Técnico en PDF", pf,
                               file_name=f"Informe_Geotecnico_{fecha.strftime('%Y%m%d')}.pdf",
                               mime="application/pdf")
