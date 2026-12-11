"""Clasificación del componente y formato de valores para mostrar."""
from config import Z_ABIERTO


def umbral_reactancia(z_mag):
    """Reactancia mínima creíble: 3 % de |Z| (y nunca menos de 2 Ω)."""
    return max(2.0, 0.03 * z_mag)


def clasificar_componente(z_mag, r_dut, x_dut):
    if z_mag >= Z_ABIERTO:
        return "Circuito abierto"
    if z_mag < 2.0:
        return "0 Ω (corto / tara)"
    u = umbral_reactancia(z_mag)
    if x_dut < -u and r_dut > 15.0:
        return "RC / RLC capacitivo"
    if x_dut > u and r_dut > 15.0:
        return "RL / RLC inductivo"
    if x_dut < -u:
        return "Capacitivo puro (C)"
    if x_dut > u:
        return "Inductivo puro (L)"
    return "Resistivo"


def formatear_ohms(valor):
    if valor >= Z_ABIERTO:
        return "Abierto (∞)"
    if valor >= 1e3:
        return f"{valor / 1e3:.3f} kΩ"
    return f"{valor:.2f} Ω"


def formatear_reactancia(x):
    signo = "+" if x >= 0 else "−"
    x = abs(x)
    if x >= 1e3:
        return f"{signo}{x / 1e3:.3f} kΩ"
    return f"{signo}{x:.2f} Ω"


def formatear_capacitancia(c_uf):
    if c_uf < 1e-3:
        return f"{c_uf * 1e6:.1f} pF"
    if c_uf < 1.0:
        return f"{c_uf * 1e3:.2f} nF"
    return f"{c_uf:.3f} µF"


def formatear_inductancia(l_mh):
    if l_mh >= 1e3:
        return f"{l_mh / 1e3:.3f} H"
    return f"{l_mh:.3f} mH"
