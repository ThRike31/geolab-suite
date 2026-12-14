"""Tema visual estático de GeoLab Suite.

Solo se aplican reglas sobre clases propias y atributos estables. No se
interpolan datos de usuario en HTML y no se depende de selectores internos
frágiles de Streamlit.
"""

from __future__ import annotations

CSS = """
<style>
:root {
  --gl-navy: #0f172a;
  --gl-blue: #1d4ed8;
}
.geolab-banner {
  background: linear-gradient(120deg, #0f172a 0%, #1e3a5f 100%);
  color: #ffffff;
  border-radius: 14px;
  padding: 1.35rem 1.6rem;
  margin-bottom: 1rem;
  border: 1px solid rgba(255,255,255,0.12);
}
.geolab-banner h1 {
  color: #ffffff;
  font-size: 1.55rem;
  line-height: 1.2;
  margin: 0;
  letter-spacing: -0.02em;
}
.geolab-banner p {
  color: #cbd5e1;
  font-size: 0.88rem;
  margin: 0.35rem 0 0 0;
}
.geolab-kicker {
  color: #93c5fd;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  margin-bottom: 0.25rem;
}
.geolab-note {
  font-size: 0.83rem;
  opacity: 0.85;
}
.geolab-pill {
  display: inline-block;
  border: 1px solid rgba(128,128,128,0.35);
  border-radius: 999px;
  padding: 0.2rem 0.65rem;
  font-size: 0.78rem;
  margin: 0 0.25rem 0.25rem 0;
}
</style>
"""


def cargar_css() -> None:
    """Inyecta únicamente el CSS constante del tema."""
    import streamlit as st

    st.markdown(CSS, unsafe_allow_html=True)
