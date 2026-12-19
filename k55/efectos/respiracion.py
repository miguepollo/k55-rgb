import math

from . import efecto

RESPIRACIONES_POR_FASE = 0.25


def curva(x):
    return (1 - math.cos(2 * math.pi * x)) / 2


@efecto("respiracion", "Respiración", animado=True, icono=0xF1084)
def respiracion(ctx):
    nivel = max(0.0, min(1.0, curva((ctx.fase * RESPIRACIONES_POR_FASE) % 1.0)))
    color = tuple(round(v * nivel) for v in ctx.color_efecto("respiracion"))
    return [color] * ctx.columnas
