from . import efecto


@efecto("apagado", "Apagado", icono=0xF0425)
def apagado(ctx):
    return [(0, 0, 0)] * ctx.columnas
