from .. import colores
from . import efecto


@efecto("fijo", "Color fijo", icono=0xF00C9)
def fijo(ctx):
    return [colores.hex_rgb(ctx.cfg["fijo"]["color"])] * ctx.columnas
