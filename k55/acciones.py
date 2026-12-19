import copy
import re

from . import config, efectos

CAMPOS_TEMA = ("acento", "segundo", "sat", "piso", "invertir")
CLAVE_TEMA = re.compile(r"^[A-Za-z0-9_]+$")
BOOLEANOS = {
    "true": True, "on": True, "si": True, "sí": True, "1": True,
    "false": False, "off": False, "no": False, "0": False,
}


def poner_modo(nombre, colores=()):
    registro = efectos.cargar()
    if nombre not in registro:
        raise ValueError(f"modo desconocido {nombre!r}; disponibles: {', '.join(registro)}")
    extra = [config.normalizar_color(c) for c in colores]
    if nombre == "fijo" and len(extra) > 1:
        raise ValueError("el modo fijo admite un solo color")
    if nombre == "degradado" and len(extra) not in (0, 2):
        raise ValueError("el modo degradado necesita dos colores (desde hasta)")
    if nombre not in ("fijo", "degradado") and extra:
        raise ValueError(f"el modo {nombre} no admite colores")

    def aplicar(cfg):
        cfg["general"]["modo"] = nombre
        cfg["general"]["hardware"] = False
        if nombre == "fijo" and extra:
            cfg["fijo"]["color"] = extra[0]
        if nombre == "degradado" and extra:
            cfg["degradado"]["desde"], cfg["degradado"]["hasta"] = extra

    config.actualizar(aplicar)


def _clave(campo, texto):
    if not CLAVE_TEMA.match(texto):
        raise ValueError(f"{campo}: «{texto}» no es un nombre de color del tema (letras, cifras y _)")
    return texto


def _numero(campo, texto, minimo, maximo):
    try:
        n = float(str(texto).strip().replace(",", "."))
    except ValueError:
        raise ValueError(f"{campo}: «{texto}» no es un número")
    if not minimo <= n <= maximo:
        raise ValueError(f"{campo} debe estar entre {minimo:g} y {maximo:g}")
    return round(n, 4)


def _convertir_tema(campo, texto, actual):
    defecto = config.DEFECTOS["tema"]
    if campo == "acento":
        return defecto["acento"] if texto == "auto" else _clave(campo, texto)
    if campo == "segundo":
        return list(defecto["segundo"]) if texto == "auto" else [_clave(campo, texto)]
    if campo == "sat":
        return _numero(campo, texto, 0, 4)
    if campo == "piso":
        return _numero(campo, texto, 0, 1)
    if texto == "alternar":
        return not actual["invertir"]
    if texto.lower() not in BOOLEANOS:
        raise ValueError("invertir: usa sí, no o alternar")
    return BOOLEANOS[texto.lower()]


def poner_tema(campo, valor=None):
    if campo != "restaurar" and campo not in CAMPOS_TEMA:
        raise ValueError(f"ajuste desconocido {campo!r}; disponibles: {', '.join(CAMPOS_TEMA)}, restaurar")
    if campo != "restaurar" and valor is None:
        raise ValueError(f"falta el valor de {campo}")
    cambios = {}

    def aplicar(cfg):
        tema = cfg["tema"]
        if campo == "restaurar":
            tema.update(copy.deepcopy(config.DEFECTOS["tema"]))
            cambios.update(tema)
        else:
            tema[campo] = _convertir_tema(campo, str(valor).strip(), tema)
            cambios[campo] = tema[campo]

    config.actualizar(aplicar)
    return cambios


def poner_hardware(valor):
    config.actualizar(lambda cfg: cfg["general"].update(hardware=valor))
