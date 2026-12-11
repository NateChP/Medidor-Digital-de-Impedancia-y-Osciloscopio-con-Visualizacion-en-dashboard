"""
filtro_impedancia.py  (v2)
Filtro por bloques para el dashboard del medidor de impedancia.

  ESP32 (~40 lecturas/s) -> push() acumula 10 -> 1 dato limpio cada 0.25 s

Cada bloque pasa por:
  1) Rango físico        : descarta NaN, |Z| imposible, Vpp fuera de rango, señal saturada
  2) Rango adaptativo    : descarta lo que se aleje de la mediana más de k·sigma (MAD)
  3) Mínimos cuadrados   : recta sobre las lecturas que sobrevivieron
Se filtran R y X; |Z|, θ, C y L se derivan de los valores limpios.
"""
import math
import numpy as np


class FiltroBloque:
    def __init__(self, n=10, k=3.0, evaluar_en="final",
                 z_min=0.0, z_max=500000.0, min_validos=5,
                 vpp_min=0.05, vpp_max=3.3, paso=None):
        self.n, self.k, self.evaluar_en = n, k, evaluar_en
        self.paso = paso or n       # paso=n: bloques separados; paso<n: ventana deslizante
        self.nuevas = 0
        self.z_min, self.z_max = z_min, z_max
        self.min_validos = min_validos
        self.vpp_min, self.vpp_max = vpp_min, vpp_max
        self.buf = []
        self.ultimo_ok = None
        self.bloque_listo = False   # True en el push() que completó un bloque
        self.motivo = "ok"          # ok | saturada | rango | ruido

    def reset(self):
        self.buf = []
        self.nuevas = 0
        self.ultimo_ok = None
        self.bloque_listo = False

    # ---------- etapa 1: rango físico ----------
    def _motivo_invalida(self, s):
        try:
            if s.get("saturada"):
                return "saturada"
            if s.get("invalida"):
                return s["invalida"]
            r, x = float(s["R"]), float(s["X"])
            if not (math.isfinite(r) and math.isfinite(x)):
                return "rango"
            if not (self.z_min <= math.hypot(r, x) <= self.z_max):
                return "rango"
            for clave in ("vpp_a", "vpp_b"):
                if not (self.vpp_min <= float(s[clave]) <= self.vpp_max):
                    return "rango"
            return None
        except (KeyError, TypeError, ValueError):
            return "rango"

    # ---------- etapa 2: rango adaptativo ----------
    def _mascara_atipicos(self, y, piso):
        med = np.median(y)
        sigma = max(1.4826 * np.median(np.abs(y - med)), piso)
        return np.abs(y - med) <= self.k * sigma

    # ---------- etapa 3: mínimos cuadrados ----------
    def _ajuste(self, t, y):
        if len(y) < 3:
            return float(np.mean(y))
        m, b = np.polyfit(t, y, 1)
        t_eval = t[-1] if self.evaluar_en == "final" else float(np.mean(t))
        return float(m * t_eval + b)

    def push(self, lectura):
        """lectura: dict con R, X, f, vpp_a, vpp_b, vbias y opcional saturada (bool).
        Devuelve un dict limpio al completar el bloque; si no, None."""
        self.buf.append(lectura)
        if len(self.buf) > self.n:
            self.buf.pop(0)
        self.nuevas += 1
        self.bloque_listo = len(self.buf) >= self.n and self.nuevas >= self.paso
        if not self.bloque_listo:
            return None
        self.nuevas = 0
        return self._procesar(list(self.buf))

    def _procesar(self, bloque):
        idx, motivos = [], []
        for i, s in enumerate(bloque):
            m = self._motivo_invalida(s)
            (motivos.append(m) if m else idx.append(i))
        if len(idx) < self.min_validos:
            if "saturada" in motivos:
                self.motivo = "saturada"
            elif "ventana" in motivos:
                self.motivo = "ventana"
            else:
                self.motivo = "rango"
            return self._fallback(len(idx), len(bloque))

        t = np.array(idx, dtype=float)
        R = np.array([bloque[i]["R"] for i in idx], dtype=float)
        X = np.array([bloque[i]["X"] for i in idx], dtype=float)

        piso = max(0.005 * math.hypot(np.median(R), np.median(X)), 0.5)  # Ω
        ok = self._mascara_atipicos(R, piso) & self._mascara_atipicos(X, piso)
        if ok.sum() < self.min_validos:
            self.motivo = "ruido"
            return self._fallback(int(ok.sum()), len(bloque))
        t, R, X = t[ok], R[ok], X[ok]
        idx = [i for i, g in zip(idx, ok) if g]

        r, x = self._ajuste(t, R), self._ajuste(t, X)
        f = float(np.mean([bloque[i]["f"] for i in idx]))
        w = 2 * math.pi * f
        media = lambda c: float(np.mean([bloque[i][c] for i in idx]))

        self.motivo = "ok"
        out = {
            "freq": f,
            "va_vpp": media("vpp_a"), "vb_vpp": media("vpp_b"),
            "fase_deg": math.degrees(math.atan2(x, r)),
            "z_mag": math.hypot(r, x), "r_dut": r, "x_dut": x,
            "c_uf": (1e6 / (w * -x)) if (x < 0 and w > 0) else 0.0,
            "l_mh": (1e3 * x / w) if (x > 0 and w > 0) else 0.0,
            "vbias_v": media("vbias"),
            "usadas": int(ok.sum()), "total": len(bloque), "repetido": False,
        }
        self.ultimo_ok = out
        return out

    def _fallback(self, validas, total):
        """Bloque malo: repite el último dato bueno (sin saltos en la gráfica)."""
        if self.ultimo_ok is None:
            return None
        d = dict(self.ultimo_ok)
        d.update(usadas=validas, total=total, repetido=True)
        return d
