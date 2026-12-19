import glob
import os
import select
import time

SUFIJO_ID = "00001B1C:00002B20"
COLUMNAS = 8


def paquete(datos):
    return bytes(datos).ljust(64, b"\x00")


SOFTWARE = paquete([0x08, 0x01, 0x03, 0x00, 0x02])
HARDWARE = paquete([0x08, 0x01, 0x03, 0x00, 0x01])
ABRIR_LUZ = paquete([0x08, 0x0D, 0x00, 0x22, 0x00])
CABECERA_FOTOGRAMA = bytes([0x08, 0x06, 0x00, 0x1D, 0, 0, 0, 0x12, 0, 0, 0, 0])


def fotograma(colores):
    if len(colores) != COLUMNAS:
        raise ValueError(f"se esperaban {COLUMNAS} colores")
    datos = bytes(min(255, max(0, int(round(v)))) for rgb in colores for v in rgb)
    return paquete(CABECERA_FOTOGRAMA + datos)


def buscar_nodo():
    for uevent in sorted(glob.glob("/sys/class/hidraw/hidraw*/device/uevent")):
        try:
            with open(uevent) as f:
                props = dict(l.strip().split("=", 1) for l in f if "=" in l)
        except OSError:
            continue
        if (props.get("HID_ID", "").upper().endswith(SUFIJO_ID)
                and props.get("HID_PHYS", "").endswith("/input1")):
            return "/dev/" + os.path.basename(os.path.dirname(os.path.dirname(uevent)))
    return None


def correcto(resp, comando):
    return resp is not None and len(resp) > 2 and resp[1] == comando and resp[2] == 0


class Teclado:
    def __init__(self):
        self.fd = None
        self.nodo = None
        self.listo = False
        self.ultimo_estado = None

    @property
    def conectado(self):
        return self.fd is not None

    def conectar(self):
        if self.fd is not None:
            return True
        nodo = buscar_nodo()
        if not nodo:
            return False
        self.fd = os.open(nodo, os.O_RDWR | os.O_NONBLOCK)
        self.nodo = nodo
        self.listo = False
        self.ultimo_estado = None
        return True

    def cerrar(self):
        fd, self.fd = self.fd, None
        self.listo = False
        self.nodo = None
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass

    def _vaciar(self):
        while select.select([self.fd], [], [], 0)[0]:
            try:
                os.read(self.fd, 64)
            except BlockingIOError:
                break

    def intercambio(self, datos, espera=0.5):
        self._vaciar()
        os.write(self.fd, datos)
        limite = time.monotonic() + espera
        while True:
            resto = limite - time.monotonic()
            if resto <= 0:
                return None
            if select.select([self.fd], [], [], resto)[0]:
                try:
                    resp = os.read(self.fd, 64)
                except BlockingIOError:
                    continue
                if len(resp) > 2 and resp[1] == datos[1]:
                    self.ultimo_estado = resp[2]
                    return resp

    def iniciar_software(self):
        a = self.intercambio(SOFTWARE)
        b = self.intercambio(ABRIR_LUZ)
        self.listo = correcto(a, 0x01) and correcto(b, 0x0D)
        return self.listo

    def enviar(self, colores):
        return correcto(self.intercambio(fotograma(colores)), 0x06)

    def modo_hardware(self):
        resp = self.intercambio(HARDWARE)
        self.listo = False
        return correcto(resp, 0x01)
