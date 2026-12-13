# ⚙️ GeoLab Suite v2.0

**Sistema Automatizado de Procesamiento Geotécnico**  
Curso: Mecánica de Suelos — Proyecto Final

---

## 📦 Instalación

### 1. Requisitos previos
- **Python 3.9+** instalado
- **Visual Studio Code** con la extensión de Python

### 2. Crear entorno virtual (recomendado)
```bash
cd geolab-suite
python -m venv venv

# Windows (PowerShell)
.\venv\Scripts\Activate.ps1

# Windows (CMD)
.\venv\Scripts\activate.bat
```

### 3. Instalar dependencias
```bash
pip install -r requirements.txt
```

### 4. Ejecutar la aplicación
```bash
streamlit run app.py
```

La aplicación se abrirá automáticamente en tu navegador en `http://localhost:8501`.

---

## 📋 Módulos Disponibles

| N° | Módulo | Normativa |
|----|--------|-----------|
| 1 | Contenido de Humedad | ASTM D2216 / NTP 339.127 |
| 2 | Granulometría por Tamizado | ASTM D6913 / NTP 339.128 |
| 3 | Límites de Atterberg + Clasificación SUCS / AASHTO | ASTM D4318, D2487 / AASHTO M 145 |
| 4 | Gravedad Específica (Gs) | ASTM D854 / NTP 339.131 |
| 5 | Compactación Proctor (Estándar / Modificado) | ASTM D698 / D1557 |
| 6 | Ensayo CBR | ASTM D1883 / NTP 339.145 |
| 7 | Corte Directo | ASTM D3080 / NTP 339.171 |
| 8 | Compresión No Confinada | ASTM D2166 / NTP 339.167 |
| 9 | Consolidación Unidimensional | ASTM D2435 / NTP 339.154 |
| 10 | Densidad de Campo (Cono de Arena) | ASTM D1556 / NTP 339.143 |
| 11 | Exportar Dossier Técnico (PDF) | — |

---

## 🛠 Tecnologías

- **Streamlit** — Interfaz web interactiva
- **NumPy / SciPy** — Cálculos numéricos e interpolación
- **Pandas** — Manejo de tablas de datos
- **Matplotlib** — Gráficas técnicas profesionales
- **ReportLab** — Generación de informes PDF

---

## 📄 Licencia

Proyecto académico — Uso educativo.
