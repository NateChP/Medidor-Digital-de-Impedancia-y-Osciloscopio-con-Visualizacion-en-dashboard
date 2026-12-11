"""Exportación a CSV en un hilo aparte: la ventana no se congela."""
import csv
import threading
import time

CABECERA = [
    "hora", "t_s", "freq_hz", "va_vpp", "vb_vpp", "fase_deg", "z_mag_ohm", "r_ohm", "x_ohm",
    "c_uf", "l_mh", "vbias_v", "boton", "sat", "lect_usadas", "lect_total",
]


def exportar_async(ruta, filas, al_terminar):
    """filas: lista de tuplas del Procesador. al_terminar(ok, mensaje) se llama desde el hilo."""
    def trabajo():
        try:
            with open(ruta, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(CABECERA)
                lote = []
                for ts, t, *resto in filas:
                    ms = int((ts % 1) * 1000)
                    hora = time.strftime("%H:%M:%S", time.localtime(ts)) + f".{ms:03d}"
                    lote.append([hora, f"{t:.3f}", *resto])
                    if len(lote) >= 5000:
                        w.writerows(lote)
                        lote.clear()
                w.writerows(lote)
            al_terminar(True, f"{len(filas)} filas guardadas en:\n{ruta}")
        except Exception as e:      # noqa: BLE001
            al_terminar(False, str(e))

    threading.Thread(target=trabajo, daemon=True).start()
