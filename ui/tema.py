"""Colores, fuentes y estilos. Paleta tomada de los logos de la UNMSM y la FIEE."""
import sys
from tkinter import ttk

# --- Paleta ---
MARINO = "#1B2A7A"       # azul del logo FIEE
MARINO_OSC = "#111B52"
DORADO = "#E0A526"       # dorado del escudo UNMSM
ROJO_FIEE = "#B3262E"
FONDO = "#EEF1F7"
BLANCO = "#FFFFFF"
BORDE = "#D5DAE6"
TEXTO = "#1F2430"
GRIS = "#6B7280"
OK = "#15803D"
AVISO = "#C2410C"
ERROR = "#B91C1C"

# Color por magnitud (se repite en tarjetas y gráficas)
COLOR = {
    "freq": "#0E7490",
    "z": "#7C3AED",
    "r": "#2563EB",
    "x": "#EA580C",
    "c": "#059669",
    "l": "#B45309",
    "va": "#DC2626",
    "vb": "#2563EB",
}

_win = sys.platform.startswith("win")
FUENTE = "Segoe UI" if _win else "DejaVu Sans"
F_TITULO = (FUENTE, 20, "bold")
F_SUBTITULO = (FUENTE, 10)
F_ETIQUETA = (FUENTE, 8, "bold")
F_VALOR = (FUENTE, 17, "bold")
F_VALOR_PEQ = (FUENTE, 14, "bold")
F_SUB = (FUENTE, 8)
F_INFO = (FUENTE, 10)
F_INFO_B = (FUENTE, 10, "bold")


def aplicar_estilos(root):
    root.configure(bg=FONDO)
    st = ttk.Style(root)
    st.theme_use("clam")
    st.configure(".", font=(FUENTE, 9), background=FONDO, foreground=TEXTO)
    st.configure("TFrame", background=FONDO)
    st.configure("TLabel", background=FONDO, foreground=TEXTO)
    st.configure("TCheckbutton", background=FONDO, foreground=TEXTO)
    st.configure("TCombobox", padding=4)
    st.configure("TButton", padding=(12, 6), background=BLANCO, foreground=MARINO,
                 bordercolor=BORDE, focusthickness=0, relief="flat")
    st.map("TButton", background=[("active", "#E3E8F5")])
    st.configure("Acento.TButton", background=MARINO, foreground=BLANCO,
                 bordercolor=MARINO, font=(FUENTE, 9, "bold"))
    st.map("Acento.TButton", background=[("active", MARINO_OSC)])
    st.configure("Peligro.TButton", background=ROJO_FIEE, foreground=BLANCO,
                 bordercolor=ROJO_FIEE, font=(FUENTE, 9, "bold"))
    st.map("Peligro.TButton", background=[("active", "#8F1C23")])
    return st
