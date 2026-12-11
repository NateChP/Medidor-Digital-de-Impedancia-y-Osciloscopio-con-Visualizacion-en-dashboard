"""Lectura de una línea del ESP32. Sin dependencias de la interfaz."""
from config import CAMPOS, DT_US_DEFECTO, V_SAT_ALTO, V_SAT_BAJO


def parsear(linea):
    """Devuelve (datos, onda_va, onda_vb, dt_us, saturada_por_onda) o (None, n_campos) si falla."""
    metricas, _, onda = linea.partition("|")
    partes = metricas.split(",")
    n = len(CAMPOS)
    if len(partes) not in (n, n + 1):
        return None, len(partes)
    try:
        valores = [float(x) for x in partes]
    except ValueError:
        return None, -1
    datos = dict(zip(CAMPOS, valores))
    dt_us = valores[n] if len(partes) == n + 1 else DT_US_DEFECTO

    va, vb = [], []
    if onda:
        for par in onda.split(";"):
            a, sep, b = par.partition(":")
            if sep:
                try:
                    va.append(float(a))
                    vb.append(float(b))
                except ValueError:
                    pass
    sat_onda = bool(va) and (
        max(va) >= V_SAT_ALTO or min(va) <= V_SAT_BAJO or
        max(vb) >= V_SAT_ALTO or min(vb) <= V_SAT_BAJO
    )
    return (datos, va, vb, dt_us, sat_onda), n
