from . import colores, config
from .proto import COLUMNAS


class Contexto:
    columnas = COLUMNAS

    def __init__(self, cfg, tema, fase):
        self.cfg = cfg
        self.tema = tema or {}
        self.fase = fase

    @property
    def velocidad(self):
        return self.cfg["general"]["velocidad"]

    def ajustes(self, nombre):
        return self.cfg["efectos"].get(nombre, {})

    def degradado_tema(self):
        return colores.degradado_tema(self.tema, self.cfg["tema"])

    def color_efecto(self, nombre):
        valor = self.ajustes(nombre).get("color", "tema")
        if valor != "tema" and colores.es_hex(valor):
            return colores.hex_rgb(config.normalizar_color(valor))
        return colores.acento_tema(self.tema, self.cfg["tema"])
