from . import efecto

COLUMNAS_POR_FASE = 1.5


@efecto("tema_ciclo", "Degradado del tema en movimiento", animado=True, icono=0xF06A0)
def tema_ciclo(ctx):
    base = ctx.degradado_tema()
    anillo = base + base[-2:0:-1]
    n = len(anillo)
    salida = []
    for i in range(ctx.columnas):
        x = (ctx.fase * COLUMNAS_POR_FASE + i) % n
        a = int(x)
        f = x - a
        p, q = anillo[a], anillo[(a + 1) % n]
        salida.append(tuple(round(p[k] + (q[k] - p[k]) * f) for k in range(3)))
    return salida
