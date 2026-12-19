import importlib
import pkgutil
import sys
from dataclasses import dataclass
from typing import Callable

REGISTRO = {}


@dataclass(frozen=True)
class Efecto:
    nombre: str
    etiqueta: str
    animado: bool
    icono: int
    render: Callable


def efecto(nombre, etiqueta, animado=False, icono=0xF0068):
    def decorar(funcion):
        REGISTRO[nombre] = Efecto(nombre, etiqueta, animado, icono, funcion)
        return funcion

    return decorar


def cargar():
    if REGISTRO:
        return REGISTRO
    for modulo in pkgutil.iter_modules(__path__):
        if modulo.name.startswith("_"):
            continue
        try:
            importlib.import_module(f"{__name__}.{modulo.name}")
        except Exception as error:
            print(f"efecto {modulo.name} no se pudo cargar: {error}", file=sys.stderr, flush=True)
    return REGISTRO
