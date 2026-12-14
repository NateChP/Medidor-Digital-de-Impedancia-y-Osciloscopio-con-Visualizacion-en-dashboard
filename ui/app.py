"""Ventana principal: arma el encabezado, los controles, las tarjetas y las gráficas."""
import os
import queue
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import serial.tools.list_ports

import config as C
from clasificador import (clasificar_componente, formatear_capacitancia, formatear_inductancia,
                          formatear_ohms, formatear_reactancia, umbral_reactancia)
from exportador import exportar_async
from procesador import Procesador
from serial_worker import LectorSerial
from ui import tema as T
from ui.graficas import GraficaOnda, GraficaTemporal
from ui.tarjetas import Tarjeta, TarjetaVoltaje

NIVEL_COLOR = {"ok": T.OK, "warn": T.AVISO, "error": T.ERROR, "info": T.GRIS}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Analizador de Impedancia LCR / RLC · ESP32 + XR2206 · FIEE-UNMSM")
        self.geometry("1280x840")
        self.minsize(1120, 740)
        T.aplicar_estilos(self)

        self.proc = Procesador()
        self.lector = None
        self.cola_export = queue.Queue()
        self.ver_crudos = tk.BooleanVar(value=False)
        self._n_tick = 0
        self._v = {"kpi": -1, "onda": -1, "serie": -1}
        self._imagenes = []

        self._encabezado()
        self._barra()
        self._tarjetas()
        self._info()
        self._graficas()
        self.after(C.TICK_MS, self._tick)

    # ------------------------------------------------------------------ interfaz
    def _logo(self, nombre):
        try:
            img = tk.PhotoImage(file=os.path.join(C.ASSETS, nombre))
            self._imagenes.append(img)
            return img
        except tk.TclError:
            return None

    def _encabezado(self):
        marco = tk.Frame(self, bg=T.BLANCO)
        marco.pack(fill="x")
        interior = tk.Frame(marco, bg=T.BLANCO)
        interior.pack(fill="x", padx=18, pady=8)
        interior.grid_columnconfigure(1, weight=1)

        logo_u = self._logo("logo_unmsm.png")
        logo_f = self._logo("logo_fiee.png")
        if logo_u:
            tk.Label(interior, image=logo_u, bg=T.BLANCO).grid(row=0, column=0, sticky="w")
            self.iconphoto(True, logo_u)
        centro = tk.Frame(interior, bg=T.BLANCO)
        centro.grid(row=0, column=1)
        tk.Label(centro, text="Analizador de Impedancia LCR / RLC", font=T.F_TITULO,
                 fg=T.MARINO, bg=T.BLANCO).pack()
        tk.Label(centro, text="ESP32 + XR2206  ·  Circuitos Eléctricos  ·  Facultad de Ingeniería "
                              "Electrónica y Eléctrica  ·  UNMSM",
                 font=T.F_SUBTITULO, fg=T.GRIS, bg=T.BLANCO).pack()
        if logo_f:
            tk.Label(interior, image=logo_f, bg=T.BLANCO).grid(row=0, column=2, sticky="e")
        tk.Frame(marco, bg=T.MARINO, height=5).pack(fill="x")
        tk.Frame(marco, bg=T.DORADO, height=3).pack(fill="x")

    def _barra(self):
        m = ttk.Frame(self, padding=(14, 10, 14, 4))
        m.pack(fill="x")
        ttk.Label(m, text="Puerto").pack(side="left")
        self.combo = ttk.Combobox(m, width=11, state="readonly")
        self.combo.pack(side="left", padx=(6, 4))
        self._refrescar_puertos()
        ttk.Button(m, text="↻", width=3, command=self._refrescar_puertos).pack(side="left")
        ttk.Label(m, text="Baudrate").pack(side="left", padx=(14, 0))
        self.baud = ttk.Combobox(m, width=8, state="readonly", values=C.BAUDIOS)
        self.baud.set(C.BAUDIO_DEFECTO)
        self.baud.pack(side="left", padx=6)
        self.btn = ttk.Button(m, text="Conectar", style="Acento.TButton", command=self._alternar)
        self.btn.pack(side="left", padx=(14, 6))
        self.btn_csv = ttk.Button(m, text="Exportar CSV", command=self._exportar)
        self.btn_csv.pack(side="left", padx=3)
        ttk.Button(m, text="Limpiar", command=self._limpiar).pack(side="left", padx=3)
        ttk.Checkbutton(m, text="Ver crudos", variable=self.ver_crudos).pack(side="left", padx=10)
        self.estado = tk.Label(m, text="● Desconectado", font=T.F_INFO_B, fg=T.ERROR, bg=T.FONDO)
        self.estado.pack(side="right")
        self.i_fps = tk.StringVar(value="")
        tk.Label(m, textvariable=self.i_fps, font=T.F_SUB, fg=T.GRIS, bg=T.FONDO).pack(side="right", padx=14)

    def _tarjetas(self):
        marco = tk.Frame(self, bg=T.FONDO)
        marco.pack(fill="x", padx=14, pady=(6, 4))
        col = T.COLOR
        self.t_freq = Tarjeta(marco, "Frecuencia", col["freq"])
        self.t_z = Tarjeta(marco, "Magnitud |Z|", col["z"])
        self.t_r = Tarjeta(marco, "Resistencia R", col["r"])
        self.t_x = Tarjeta(marco, "Reactancia X", col["x"])
        self.t_c = Tarjeta(marco, "Capacitancia C", col["c"])
        self.t_l = Tarjeta(marco, "Inductancia L", col["l"])
        self.t_v = TarjetaVoltaje(marco, "Voltaje Vpp")
        for i, t in enumerate((self.t_freq, self.t_z, self.t_r, self.t_x, self.t_c, self.t_l, self.t_v)):
            t.grid(row=0, column=i, sticky="nsew", padx=4)
            marco.grid_columnconfigure(i, weight=1, uniform="tarjeta")

    def _info(self):
        f = tk.Frame(self, bg=T.BLANCO, highlightbackground=T.BORDE, highlightthickness=1)
        f.pack(fill="x", padx=18, pady=(4, 6))
        self.i_tipo = tk.StringVar(value="--")
        self.i_fase = tk.StringVar(value="--")
        self.i_bias = tk.StringVar(value="--")
        self.i_boton = tk.StringVar(value="--")
        self.i_diag = tk.StringVar(value="Esperando datos…")

        def par(texto, var):
            tk.Label(f, text=texto, font=T.F_INFO, fg=T.GRIS, bg=T.BLANCO).pack(side="left", padx=(14, 4), pady=7)
            lbl = tk.Label(f, textvariable=var, font=T.F_INFO_B, fg=T.TEXTO, bg=T.BLANCO)
            lbl.pack(side="left")
            return lbl

        par("Tipo detectado", self.i_tipo)
        par("Desfase θ", self.i_fase)
        par("Vbias", self.i_bias)
        self.l_boton = par("Pulsador D25", self.i_boton)
        self.l_diag = tk.Label(f, textvariable=self.i_diag, font=T.F_INFO_B, fg=T.GRIS, bg=T.BLANCO)
        self.l_diag.pack(side="right", padx=14)

    def _graficas(self):
        marco = tk.Frame(self, bg=T.FONDO)
        marco.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        marco.grid_rowconfigure(0, weight=1)
        marco.grid_rowconfigure(1, weight=1)
        marco.grid_columnconfigure(0, weight=1, uniform="g")
        marco.grid_columnconfigure(1, weight=1, uniform="g")
        col = T.COLOR
        self.g_z = GraficaTemporal(marco, "Magnitud de impedancia |Z| (Ω)",
                                   [("z_mag", col["z"], "|Z|")], min_span=20.0)
        self.g_rx = GraficaTemporal(marco, "Resistencia R y reactancia X (Ω)",
                                    [("r_dut", col["r"], "R (real)"), ("x_dut", col["x"], "X (imaginaria)")],
                                    min_span=20.0)
        self.g_onda = GraficaOnda(marco)
        self.g_z.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        self.g_rx.grid(row=0, column=1, sticky="nsew", padx=4, pady=4)
        self.g_onda.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=4, pady=4)

    # ------------------------------------------------------------------ conexión
    def _refrescar_puertos(self):
        puertos = [p.device for p in serial.tools.list_ports.comports()]
        self.combo["values"] = puertos
        if puertos and not self.combo.get():
            self.combo.set(puertos[0])

    def _alternar(self):
        if self.lector is None:
            puerto = self.combo.get()
            if not puerto:
                messagebox.showwarning("Aviso", "Selecciona un puerto serial")
                return
            self.lector = LectorSerial(puerto, int(self.baud.get()), self.proc)
            self.lector.start()
            self.btn.config(text="Desconectar", style="Peligro.TButton")
            self.estado.config(text=f"● Conectado a {puerto}", fg=T.OK)
        else:
            self._desconectar()

    def _desconectar(self):
        if self.lector:
            self.lector.detener()
            self.lector = None
        self.btn.config(text="Conectar", style="Acento.TButton")
        self.estado.config(text="● Desconectado", fg=T.ERROR)
        self.i_fps.set("")

    # ------------------------------------------------------------------ ciclo de refresco
    def _tick(self):
        try:
            if self.lector and self.lector.error:
                msg, self.lector.error = self.lector.error, None
                self._desconectar()
                messagebox.showerror("Error de conexión", msg)
            self._revisar_exportacion()

            s = self.proc.snapshot_kpi()
            if s["v_kpi"] != self._v["kpi"]:
                self._v["kpi"] = s["v_kpi"]
                self._mostrar(s)
            if s["v_onda"] != self._v["onda"]:
                self._v["onda"] = s["v_onda"]
                vbias = s["limpio"]["vbias_v"] if s["limpio"] else None
                self.g_onda.actualizar(self.proc.snapshot_onda(), vbias)

            self._n_tick += 1
            hay_cambio = s["v_serie"] != self._v["serie"]
            if self._n_tick % C.GRAFICAS_CADA == 0 and (hay_cambio or self.lector):
                self._v["serie"] = s["v_serie"]
                crudos = self.ver_crudos.get()
                snap = self.proc.snapshot_series(crudos)
                self.g_z.actualizar(snap, crudos)
                self.g_rx.actualizar(snap, crudos)
        finally:
            self.after(C.TICK_MS, self._tick)

    def _mostrar(self, s):
        d = s["limpio"]
        texto, nivel = s["diag"]
        self.i_diag.set(("● " if nivel != "info" else "") + texto)
        self.l_diag.config(fg=NIVEL_COLOR[nivel])
        if s["fps"]:
            f = s["fps"]
            txt = f"{f['fps']:.0f} lect/s"
            if "n" in f and f["fps"] < 38:      # detalle solo cuando no se llega a 40
                txt += f"  (adq {f['adq']:.1f} / calc {f['calc']:.1f} / env {f['env']:.1f} ms, N={f['n']})"
            self.i_fps.set(txt)

        if s["boton"] == 0:
            self.i_boton.set("TARANDO (0 Ω)")
            self.l_boton.config(fg=T.MARINO)
        else:
            self.i_boton.set("LIBRE")
            self.l_boton.config(fg=T.GRIS)
        if not d:
            return

        freq = d["freq"]
        self.t_freq.poner(f"{freq / 1000:.3f} kHz" if freq >= 1000 else f"{freq:.1f} Hz", "XR2206")
        self.t_v.poner(f"{d['va_vpp']:.3f} Vpp", f"{d['vb_vpp']:.3f} Vpp")
        self.i_bias.set(f"{d['vbias_v']:.3f} V")

        if s["abierto"]:
            self.i_tipo.set("Circuito abierto")
            self.i_fase.set("--")
            self.t_z.poner("Abierto", "sin DUT")
            for t in (self.t_r, self.t_x, self.t_c, self.t_l):
                t.poner("--")
            return

        z, r, x = d["z_mag"], d["r_dut"], d["x_dut"]
        self.i_tipo.set(clasificar_componente(z, r, x))
        self.i_fase.set(f"{d['fase_deg']:+.2f} °")
        self.t_z.poner(formatear_ohms(z), "módulo")
        self.t_r.poner(formatear_ohms(r), "parte real")
        self.t_x.poner(formatear_reactancia(x), "parte imaginaria")
        u = umbral_reactancia(z)
        if d["c_uf"] > 0 and x < -u:
            self.t_c.poner(formatear_capacitancia(d["c_uf"]), "equivalente serie")
        else:
            self.t_c.poner("--")
        if d["l_mh"] > 0 and x > u:
            self.t_l.poner(formatear_inductancia(d["l_mh"]), "equivalente serie")
        else:
            self.t_l.poner("--")

    # ------------------------------------------------------------------ acciones
    def _limpiar(self):
        self.proc.limpiar()
        for g in (self.g_z, self.g_rx, self.g_onda):
            g.vaciar()
        for t in (self.t_freq, self.t_z, self.t_r, self.t_x, self.t_c, self.t_l):
            t.poner("--")
        self.t_v.poner("--", "--")
        for v in (self.i_tipo, self.i_fase, self.i_bias, self.i_boton):
            v.set("--")
        self.i_diag.set("Esperando datos…")
        self.l_diag.config(fg=T.GRIS)
        self._v = {"kpi": -1, "onda": -1, "serie": -1}

    def _exportar(self):
        filas = self.proc.copiar_registro()
        if not filas:
            messagebox.showinfo("Sin datos", "Todavía no hay datos para exportar.")
            return
        ruta = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv")],
            initialfile="mediciones_impedancia.csv")
        if not ruta:
            return
        self.btn_csv.config(state="disabled", text="Exportando…")
        exportar_async(ruta, filas, lambda ok, msg: self.cola_export.put((ok, msg)))

    def _revisar_exportacion(self):
        try:
            ok, msg = self.cola_export.get_nowait()
        except queue.Empty:
            return
        self.btn_csv.config(state="normal", text="Exportar CSV")
        (messagebox.showinfo if ok else messagebox.showerror)(
            "Exportado" if ok else "Error al exportar", msg)

    def on_close(self):
        self._desconectar()
        self.destroy()


def main():
    app = App()
    app.protocol("WM_DELETE_WINDOW", app.on_close)
    app.mainloop()
