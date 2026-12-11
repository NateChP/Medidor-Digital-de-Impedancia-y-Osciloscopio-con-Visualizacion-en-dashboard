"""
Procesa cada línea del ESP32 FUERA del hilo de la interfaz.

El hilo lector llama a procesar_linea(); la interfaz solo pide instantáneas
(snapshot_*) cada 100 ms. Así la ventana nunca se queda esperando datos.
"""
import threading
import time
from collections import deque

import numpy as np

import config as C
import protocolo
from filtro_impedancia import FiltroBloque

CLAVES_SERIE = ("z_mag", "r_dut", "x_dut")


class Procesador:
    def __init__(self):
        self.lock = threading.Lock()
        self.filtro = FiltroBloque(n=C.BLOQUE, k=C.K_ATIPICOS,
                                   evaluar_en=C.EVALUAR_EN, paso=C.PASO)
        self.t0 = time.monotonic()
        self._vaciar()

    def _vaciar(self):
        self.t_hist = deque(maxlen=C.MAX_PUNTOS)
        self.hist = {k: deque(maxlen=C.MAX_PUNTOS) for k in CLAVES_SERIE}
        self.t_raw = deque(maxlen=C.MAX_RAW)
        self.raw = {k: deque(maxlen=C.MAX_RAW) for k in CLAVES_SERIE}
        self.registro = deque(maxlen=C.MAX_REGISTRO)
        self.limpio = None        # último dato limpio (o lectura directa si hay circuito abierto)
        self.abierto = False
        self.boton = 1
        self.onda = None          # (t_ms, va, vb) listas; se reemplazan, nunca se modifican
        self.v_kpi = 0            # contadores de versión: la interfaz solo redibuja si cambian
        self.v_onda = 0
        self.v_serie = 0
        self.diag = ("Esperando datos…", "info")
        self.fps = None           # dict con lect/s y tiempos del firmware

    # ------------------------------------------------------------------
    def limpiar(self):
        with self.lock:
            self.filtro.reset()
            self._vaciar()

    def procesar_linea(self, linea):
        """Llamado desde el hilo lector. No toca nada de Tk."""
        if linea.startswith("#"):
            self._procesar_info(linea)
            return
        if "|" not in linea:
            return
        resultado, n = protocolo.parsear(linea)
        if resultado is None:
            if n >= 0:
                with self.lock:
                    self.diag = (f"Llegan {n} campos, se esperan {len(C.CAMPOS)}", "error")
            return
        d, va, vb, dt_us, sat_onda = resultado
        ahora = time.monotonic() - self.t0

        with self.lock:
            self.boton = int(d["boton"])
            if va and vb:
                self.onda = ([i * dt_us / 1000.0 for i in range(len(va))], va, vb)
                self.v_onda += 1

            # Circuito abierto: no se filtra, se muestra directo
            if d["z_mag"] >= C.Z_ABIERTO:
                self.filtro.reset()
                self.abierto = True
                self.limpio = d
                self.diag = ("Datos y ondas OK", "ok")
                self.v_kpi += 1
                return
            self.abierto = False

            saturada = sat_onda or d["sat"] == 1
            self.t_raw.append(ahora)
            for k in CLAVES_SERIE:
                self.raw[k].append(d[k])
            self.v_serie += 1

            limpio = self.filtro.push({
                "R": d["r_dut"], "X": d["x_dut"], "f": d["freq"],
                "vpp_a": d["va_vpp"], "vpp_b": d["vb_vpp"], "vbias": d["vbias_v"],
                "saturada": saturada and C.RECHAZAR_SATURADAS,
                "invalida": "ventana" if d["sat"] == 2 else None,
            })
            if self.filtro.bloque_listo:
                self.diag = self._diagnostico(limpio)
                self.v_kpi += 1
            if limpio is None or limpio["repetido"]:
                return

            limpio["boton"] = d["boton"]
            limpio["sat"] = 1 if saturada else 0
            self.limpio = limpio
            self.t_hist.append(ahora)
            for k in CLAVES_SERIE:
                self.hist[k].append(limpio[k])
            self.registro.append((
                time.time(), ahora, limpio["freq"], limpio["va_vpp"], limpio["vb_vpp"],
                limpio["fase_deg"], limpio["z_mag"], limpio["r_dut"], limpio["x_dut"],
                limpio["c_uf"], limpio["l_mh"], limpio["vbias_v"], limpio["boton"],
                limpio["sat"], limpio["usadas"], limpio["total"],
            ))

    def _procesar_info(self, linea):
        if not linea.startswith("#fps,"):
            return
        try:
            p = linea.split(",")
            info = {"fps": float(p[1])}
            if len(p) >= 6:
                info.update(adq=int(p[2]) / 1000, calc=int(p[3]) / 1000,
                            env=int(p[4]) / 1000, n=int(p[5]))
            with self.lock:
                self.fps = info
                self.v_kpi += 1
        except (ValueError, IndexError):
            pass

    def _diagnostico(self, limpio):
        m = self.filtro.motivo
        if m == "ok":
            return (f"Datos OK ({limpio['usadas']}/{limpio['total']} lecturas)", "ok")
        textos = {
            "saturada": "Señal recortada: baja la amplitud del XR2206",
            "ventana": "Ventana sin ciclo completo: el firmware necesita más muestras",
            "ruido": "Demasiado ruido: bloque descartado",
        }
        return (textos.get(m, "Lecturas fuera de rango: bloque descartado"), "warn")

    # ------------------------------------------------------------------
    def snapshot_kpi(self):
        with self.lock:
            return {
                "v_kpi": self.v_kpi, "v_onda": self.v_onda, "v_serie": self.v_serie,
                "limpio": dict(self.limpio) if self.limpio else None,
                "abierto": self.abierto, "boton": self.boton,
                "diag": self.diag, "fps": dict(self.fps) if self.fps else None,
            }

    def snapshot_onda(self):
        with self.lock:
            return self.onda

    def snapshot_series(self, con_crudos):
        with self.lock:
            ahora = time.monotonic() - self.t0
            out = {
                "ahora": ahora,
                "t": np.fromiter(self.t_hist, float, len(self.t_hist)),
                "hist": {k: np.fromiter(v, float, len(v)) for k, v in self.hist.items()},
            }
            if con_crudos:
                out["t_raw"] = np.fromiter(self.t_raw, float, len(self.t_raw))
                out["raw"] = {k: np.fromiter(v, float, len(v)) for k, v in self.raw.items()}
            return out

    def copiar_registro(self):
        with self.lock:
            return list(self.registro)
