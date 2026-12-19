import colorsys
import tomllib

from . import config, rutas
from .proto import COLUMNAS


def hex_rgb(texto):
    return tuple(bytes.fromhex(texto.lstrip("#")[:6]))


def rgb_hex(rgb):
    return "#%02x%02x%02x" % tuple(int(round(c)) for c in rgb)


def es_hex(valor):
    if not isinstance(valor, str):
        return False
    try:
        config.normalizar_color(valor)
    except ValueError:
        return False
    return True


def mezclar(a, b, t):
    return tuple(a[c] + (b[c] - a[c]) * t for c in range(3))


def impulsar(rgb, sat, piso):
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    s = min(1.0, s * sat + piso)
    return tuple(round(c * 255) for c in colorsys.hsv_to_rgb(h, s, v))


def degradado(a, b, columnas=COLUMNAS):
    return [
        tuple(round(a[c] + (b[c] - a[c]) * i / (columnas - 1)) for c in range(3))
        for i in range(columnas)
    ]


def cargar_tema():
    with open(rutas.TEMA, "rb") as f:
        return tomllib.load(f)


def claves_de_color(datos):
    return [k for k, v in datos.items() if es_hex(v)]


def _color_de(datos, claves):
    for k in claves:
        if es_hex(datos.get(k)):
            return hex_rgb(datos[k])
    return None


RESPALDO = ((76, 141, 255), (166, 76, 255))


def degradado_tema(datos, ajustes):
    a = _color_de(datos, [ajustes["acento"], "accent", "color4"])
    b = _color_de(datos, list(ajustes["segundo"]) + config.DEFECTOS["tema"]["segundo"])
    if a is None and b is None:
        a, b = RESPALDO
    a = a or (255, 255, 255)
    b = b or a
    colores = [
        impulsar(c, ajustes["sat"], ajustes["piso"])
        for c in degradado(a, b)
    ]
    if ajustes["invertir"]:
        colores.reverse()
    return colores


def acento_tema(datos, ajustes):
    base = _color_de(datos, [ajustes["acento"], "accent", "color4"]) or RESPALDO[0]
    return impulsar(base, ajustes["sat"], ajustes["piso"])


def escalar(colores, brillo):
    k = brillo / 100
    return [tuple(round(v * k) for v in rgb) for rgb in colores]
