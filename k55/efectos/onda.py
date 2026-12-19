import math

from . import efecto

ANCHO = 2.5
COLUMNAS_POR_FASE = 2.5
BASE = 0.08


@efecto("onda", "Onda de izquierda a derecha", animado=True, icono=0xF095B)
def onda(ctx):
    color = ctx.color_efecto("onda")
    recorrido = ctx.columnas + 2 * ANCHO
    posicion = (ctx.fase * COLUMNAS_POR_FASE) % recorrido - ANCHO
    salida = []
    for i in range(ctx.columnas):
        cresta = 0.5 * (1 + math.cos(math.pi * min(1.0, abs(i - posicion) / ANCHO)))
        nivel = BASE + (1 - BASE) * cresta
        salida.append(tuple(round(v * nivel) for v in color))
    return salida
