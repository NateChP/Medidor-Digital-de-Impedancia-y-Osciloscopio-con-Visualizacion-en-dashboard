"""Hilo lector del puerto serie. Lee en bloques (no byte a byte) y procesa fuera de la interfaz."""
import threading

import serial


class LectorSerial(threading.Thread):
    def __init__(self, puerto, baudrate, procesador):
        super().__init__(daemon=True)
        self.puerto, self.baudrate, self.procesador = puerto, baudrate, procesador
        self._parar = threading.Event()
        self.error = None          # la interfaz lo revisa y avisa una sola vez
        self.ser = None

    def run(self):
        try:
            self.ser = serial.Serial()
            self.ser.port = self.puerto
            self.ser.baudrate = self.baudrate
            self.ser.timeout = 0.05
            self.ser.dtr = False    # evita reiniciar el ESP32 al abrir el puerto
            self.ser.rts = False
            self.ser.open()
            self.ser.reset_input_buffer()
        except Exception as e:      # noqa: BLE001
            self.error = str(e)
            return

        pendiente = bytearray()
        while not self._parar.is_set():
            try:
                bloque = self.ser.read(max(1, self.ser.in_waiting))
            except Exception as e:  # noqa: BLE001
                if not self._parar.is_set():
                    self.error = str(e)
                break
            if not bloque:
                continue
            pendiente += bloque
            *lineas, pendiente_str = pendiente.split(b"\n")
            pendiente = bytearray(pendiente_str)
            if len(pendiente) > 20000:      # basura sin saltos de línea
                pendiente.clear()
            for crudo in lineas:
                linea = crudo.decode("utf-8", errors="ignore").strip()
                if linea:
                    self.procesador.procesar_linea(linea)

    def detener(self):
        self._parar.set()
        try:
            if self.ser and self.ser.is_open:
                self.ser.close()
        except Exception:               # noqa: BLE001
            pass
