"""Gráficas con matplotlib. Cada una tiene su propio lienzo para redibujar solo lo que cambia."""
import tkinter as tk

import matplotlib
matplotlib.use("TkAgg")
import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

import config as C
from ui import tema as T

matplotlib.rcParams["font.family"] = "sans-serif"
matplotlib.rcParams["font.sans-serif"] = ["Segoe UI", "Arial", "DejaVu Sans"]
matplotlib.rcParams["axes.unicode_minus"] = False


def _estilo(ax, titulo):
    ax.set_facecolor(T.BLANCO)
    ax.set_title(titulo, loc="left", fontsize=10, fontweight="bold", color=T.TEXTO, pad=8)
    ax.grid(True, alpha=0.25)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    for lado in ("left", "bottom"):
        ax.spines[lado].set_color(T.BORDE)
    ax.tick_params(labelsize=8, colors=T.GRIS)


class _Marco(tk.Frame):
    def __init__(self, master, figsize):
        super().__init__(master, bg=T.BLANCO, highlightbackground=T.BORDE, highlightthickness=1)
        self.fig = Figure(figsize=figsize, dpi=100, facecolor=T.BLANCO)
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self._animados = []      # artistas que cambian en cada refresco (se repintan sin redibujar todo)
        self._fondo = None
        self.canvas.mpl_connect("draw_event", self._al_dibujar)

    def _animar(self, *artistas):
        for a in artistas:
            a.set_animated(True)
            self._animados.append(a)

    def _al_dibujar(self, _evento):
        self._fondo = self.canvas.copy_from_bbox(self.ax.bbox)
        for a in self._animados:
            self.ax.draw_artist(a)

    def refrescar(self, completo=False):
        """completo=True: redibuja toda la figura (cambió un eje). Si no, solo repinta las líneas."""
        if completo or self._fondo is None:
            self.canvas.draw_idle()
            return
        self.canvas.restore_region(self._fondo)
        for a in self._animados:
            self.ax.draw_artist(a)
        self.canvas.blit(self.ax.bbox)


class GraficaTemporal(_Marco):
    """Series en el tiempo (últimos VENTANA_S segundos), con eje Y que solo cambia si hace falta."""

    def __init__(self, master, titulo, series, min_span):
        super().__init__(master, (5.2, 2.5))
        self.min_span = min_span
        ax = self.ax
        _estilo(ax, titulo)
        ax.set_xlim(-C.VENTANA_S, 0)
        ax.set_xlabel("tiempo (s)", fontsize=8, color=T.GRIS)
        self.fig.subplots_adjust(left=0.11, right=0.965, top=0.86, bottom=0.2)
        self.crudas, self.lineas = {}, {}
        for clave, color, etiqueta in series:       # crudas debajo, limpias encima
            self.crudas[clave] = ax.plot([], [], color=color, alpha=0.30, linewidth=0.8)[0]
        for clave, color, etiqueta in series:
            self.lineas[clave] = ax.plot([], [], color=color, linewidth=1.9, label=etiqueta)[0]
        ax.legend(loc="upper left", fontsize=8, frameon=False, ncol=len(series))
        self._animar(*self.crudas.values(), *self.lineas.values())

    def actualizar(self, snap, con_crudos):
        t = snap["t"] - snap["ahora"]
        arrays = []
        for clave, linea in self.lineas.items():
            y = snap["hist"][clave]
            linea.set_data(t, y)
            arrays.append(y)
        for clave, linea in self.crudas.items():
            if con_crudos and "raw" in snap:
                linea.set_data(snap["t_raw"] - snap["ahora"], snap["raw"][clave])
                linea.set_visible(True)
            else:
                linea.set_data([], [])
                linea.set_visible(False)
        self.refrescar(completo=self._ajustar_y(arrays))

    def _ajustar_y(self, arrays):
        """Devuelve True si hubo que cambiar el eje Y (entonces se redibuja todo)."""
        vals = np.concatenate([a for a in arrays if a.size]) if any(a.size for a in arrays) else None
        if vals is None:
            return False
        lo, hi = float(vals.min()), float(vals.max())
        span = max(hi - lo, self.min_span)
        centro = (hi + lo) / 2
        nlo, nhi = centro - span * 0.62, centro + span * 0.62
        cur_lo, cur_hi = self.ax.get_ylim()
        if lo < cur_lo or hi > cur_hi or (cur_hi - cur_lo) > 2.4 * (nhi - nlo):
            self.ax.set_ylim(nlo, nhi)
            return True
        return False

    def vaciar(self):
        for linea in list(self.lineas.values()) + list(self.crudas.values()):
            linea.set_data([], [])
        self.refrescar()


class GraficaOnda(_Marco):
    """Osciloscopio: VA y VB con la zona de saturación del ADC sombreada."""

    def __init__(self, master):
        super().__init__(master, (10.4, 2.6))
        ax = self.ax
        _estilo(ax, "Osciloscopio: señales VA y VB (V)")
        ax.set_ylim(0, 3.4)
        ax.set_xlim(0, 10)
        ax.set_xlabel("tiempo (ms)", fontsize=8, color=T.GRIS)
        ax.set_ylabel("voltaje (V)", fontsize=8, color=T.GRIS)
        self.fig.subplots_adjust(left=0.06, right=0.985, top=0.86, bottom=0.2)
        ax.axhspan(C.V_SAT_ALTO, 3.4, color=T.ROJO_FIEE, alpha=0.07, linewidth=0)
        ax.axhspan(0, C.V_SAT_BAJO, color=T.ROJO_FIEE, alpha=0.07, linewidth=0)
        self.bias = ax.axhline(1.65, color=T.GRIS, linestyle="--", linewidth=0.9, label="Vbias")
        self.l_va = ax.plot([], [], color=T.COLOR["va"], linewidth=1.8, label="VA (entrada)")[0]
        self.l_vb = ax.plot([], [], color=T.COLOR["vb"], linewidth=1.8, label="VB (nodo DUT)")[0]
        ax.legend(loc="upper right", fontsize=8, frameon=False, ncol=3)
        self._animar(self.bias, self.l_va, self.l_vb)
        self._xmax = 10.0

    def actualizar(self, onda, vbias=None):
        if not onda:
            return
        t, va, vb = onda
        self.l_va.set_data(t, va)
        self.l_vb.set_data(t, vb)
        completo = False
        if t and abs(t[-1] - self._xmax) > 0.01 * self._xmax:    # cambió la escala de tiempo
            self._xmax = t[-1]
            self.ax.set_xlim(0, self._xmax)
            completo = True
        if vbias is not None:
            self.bias.set_ydata([vbias, vbias])
        self.refrescar(completo)

    def vaciar(self):
        self.l_va.set_data([], [])
        self.l_vb.set_data([], [])
        self.refrescar()
