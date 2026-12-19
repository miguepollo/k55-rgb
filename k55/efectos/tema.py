from . import efecto


@efecto("tema", "Sincronizado con el tema", icono=0xF0E0C)
def tema(ctx):
    return ctx.degradado_tema()
