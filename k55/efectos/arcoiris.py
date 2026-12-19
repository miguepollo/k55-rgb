import colorsys

from . import efecto


@efecto("arcoiris", "Arcoíris", animado=True, icono=0xEF26)
def arcoiris(ctx):
    salida = []
    for i in range(ctx.columnas):
        tono = (i / ctx.columnas * 0.75 + ctx.fase * 0.08) % 1.0
        r, g, b = colorsys.hsv_to_rgb(tono, 1.0, 1.0)
        salida.append((round(r * 255), round(g * 255), round(b * 255)))
    return salida
