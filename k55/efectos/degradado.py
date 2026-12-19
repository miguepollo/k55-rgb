from .. import colores
from . import efecto


@efecto("degradado", "Degradado personalizado", icono=0xF174A)
def degradado(ctx):
    ajustes = ctx.cfg["degradado"]
    return colores.degradado(
        colores.hex_rgb(ajustes["desde"]), colores.hex_rgb(ajustes["hasta"]), ctx.columnas
    )
