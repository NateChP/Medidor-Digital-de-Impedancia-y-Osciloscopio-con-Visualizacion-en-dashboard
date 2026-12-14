"""Tarjetas grandes para las magnitudes principales."""
import tkinter as tk

from ui import tema as T


class Tarjeta(tk.Frame):
    """Una magnitud: título pequeño, valor grande y una línea de apoyo."""

    def __init__(self, master, titulo, color, fuente_valor=T.F_VALOR):
        super().__init__(master, bg=T.BLANCO, highlightbackground=T.BORDE, highlightthickness=1)
        tk.Frame(self, bg=color, height=5).pack(fill="x")
        tk.Label(self, text=titulo.upper(), font=T.F_ETIQUETA, fg=T.GRIS,
                 bg=T.BLANCO).pack(anchor="w", padx=12, pady=(8, 0))
        self.valor = tk.StringVar(value="--")
        self.lbl = tk.Label(self, textvariable=self.valor, font=fuente_valor, fg=color, bg=T.BLANCO)
        self.lbl.pack(anchor="w", padx=12)
        self.apoyo = tk.StringVar(value="")
        tk.Label(self, textvariable=self.apoyo, font=T.F_SUB, fg=T.GRIS,
                 bg=T.BLANCO).pack(anchor="w", padx=12, pady=(0, 8))

    def poner(self, valor, apoyo=""):
        self.valor.set(valor)
        self.apoyo.set(apoyo)


class TarjetaVoltaje(tk.Frame):
    """Voltaje Vpp de los dos nodos, cada uno con su color de la gráfica."""

    def __init__(self, master, titulo="Voltaje Vpp"):
        super().__init__(master, bg=T.BLANCO, highlightbackground=T.BORDE, highlightthickness=1)
        tk.Frame(self, bg=T.COLOR["va"], height=5).pack(fill="x")
        tk.Label(self, text=titulo.upper(), font=T.F_ETIQUETA, fg=T.GRIS,
                 bg=T.BLANCO).pack(anchor="w", padx=12, pady=(8, 0))
        self.va = tk.StringVar(value="--")
        self.vb = tk.StringVar(value="--")
        for nombre, var, color in (("A", self.va, T.COLOR["va"]), ("B", self.vb, T.COLOR["vb"])):
            fila = tk.Frame(self, bg=T.BLANCO)
            fila.pack(anchor="w", padx=12, fill="x")
            tk.Label(fila, text=nombre, font=T.F_ETIQUETA, fg=T.BLANCO, bg=color,
                     width=2).pack(side="left", padx=(0, 6))
            tk.Label(fila, textvariable=var, font=T.F_VALOR_PEQ, fg=color,
                     bg=T.BLANCO).pack(side="left")
        tk.Label(self, text="", font=T.F_SUB, bg=T.BLANCO).pack(pady=(0, 4))

    def poner(self, va, vb):
        self.va.set(va)
        self.vb.set(vb)
