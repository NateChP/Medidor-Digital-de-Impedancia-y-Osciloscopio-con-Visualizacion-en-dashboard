"""Constantes del dashboard. Todo lo que se puede ajustar está aquí."""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(BASE_DIR, "assets")

# ---------------- Serial ----------------
BAUDIOS = ["9600", "115200", "460800", "921600"]
BAUDIO_DEFECTO = "460800"

# ---------------- Protocolo (línea del ESP32) ----------------
# freq,va_vpp,vb_vpp,fase_deg,z_mag,r_dut,x_dut,c_uf,l_mh,vbias_v,boton,sat[,dt_us] | va:vb;va:vb;...
CAMPOS = [
    "freq", "va_vpp", "vb_vpp", "fase_deg",
    "z_mag", "r_dut", "x_dut", "c_uf", "l_mh",
    "vbias_v", "boton", "sat",
]
DT_US_DEFECTO = 50.0     # si el firmware no manda dt_us (13.er campo)
Z_ABIERTO = 500000.0     # |Z| desde el cual se considera circuito abierto

# ---------------- Filtro por bloques ----------------
BLOQUE = 10               # lecturas por dato limpio
PASO = 3                  # un dato limpio cada PASO lecturas nuevas (ventana deslizante)
K_ATIPICOS = 3.0          # banda: mediana ± K·sigma (menor = más estricto)
EVALUAR_EN = "final"      # "final" (menos retraso) o "centro" (más estable)
RECHAZAR_SATURADAS = True
V_SAT_ALTO = 2.98         # V: arriba el ADC del ESP32 ya no es lineal
V_SAT_BAJO = 0.08         # V: abajo el ADC se pega a 0

# ---------------- Gráficas ----------------
VENTANA_S = 20            # segundos visibles
MAX_PUNTOS = 300          # puntos limpios guardados
MAX_RAW = 900             # lecturas crudas guardadas
MAX_REGISTRO = 200000     # filas guardadas para exportar a CSV
TICK_MS = 100             # la interfaz se refresca 10 veces por segundo
GRAFICAS_CADA = 2         # las curvas de |Z|, R y X se redibujan 1 de cada 2 ticks (5 Hz)
