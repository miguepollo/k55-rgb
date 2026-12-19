import copy
import fcntl
import json
import os
import re
import tomllib

from . import rutas

DEFECTOS = {
    "general": {"modo": "tema", "brillo": 100, "velocidad": 50, "fps": 20, "hardware": False},
    "tema": {
        "acento": "accent",
        "segundo": ["color5", "magenta", "color4", "blue"],
        "sat": 1.5,
        "piso": 0.2,
        "invertir": False,
    },
    "fijo": {"color": "#ff0000"},
    "degradado": {"desde": "#ff0000", "hasta": "#0000ff"},
    "efectos": {},
}

_HEX = re.compile(r"^#?([0-9a-fA-F]{6}|[0-9a-fA-F]{3})$")


def normalizar_color(valor):
    m = _HEX.match(str(valor).strip())
    if not m:
        raise ValueError(f"color no válido: {valor!r} (usa RRGGBB o #RRGGBB)")
    h = m.group(1).lower()
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return "#" + h


def _color(valor, defecto):
    try:
        return normalizar_color(valor)
    except ValueError:
        return defecto


def _numero(valor, minimo, maximo, defecto):
    try:
        n = float(valor)
    except (TypeError, ValueError):
        return defecto
    if n != n:
        return defecto
    return float(max(minimo, min(maximo, n)))


def _entero(valor, minimo, maximo, defecto):
    return int(round(_numero(valor, minimo, maximo, defecto)))


def _booleano(valor, defecto):
    return valor if isinstance(valor, bool) else defecto


def _lista_texto(valor, defecto):
    if isinstance(valor, list) and all(isinstance(x, str) and x for x in valor):
        return list(valor)
    return list(defecto)


def _seccion(crudo, nombre):
    s = crudo.get(nombre, {})
    return s if isinstance(s, dict) else {}


def validar(crudo):
    d = DEFECTOS
    g, t = _seccion(crudo, "general"), _seccion(crudo, "tema")
    f, gr = _seccion(crudo, "fijo"), _seccion(crudo, "degradado")
    modo = g.get("modo", d["general"]["modo"])
    efectos = _seccion(crudo, "efectos")
    return {
        "general": {
            "modo": modo if isinstance(modo, str) and modo else d["general"]["modo"],
            "brillo": _entero(g.get("brillo"), 0, 100, d["general"]["brillo"]),
            "velocidad": _entero(g.get("velocidad"), 1, 100, d["general"]["velocidad"]),
            "fps": _entero(g.get("fps"), 1, 60, d["general"]["fps"]),
            "hardware": _booleano(g.get("hardware"), d["general"]["hardware"]),
        },
        "tema": {
            "acento": t["acento"] if isinstance(t.get("acento"), str) and t["acento"] else d["tema"]["acento"],
            "segundo": _lista_texto(t.get("segundo"), d["tema"]["segundo"]),
            "sat": _numero(t.get("sat"), 0, 4, d["tema"]["sat"]),
            "piso": _numero(t.get("piso"), 0, 1, d["tema"]["piso"]),
            "invertir": _booleano(t.get("invertir"), d["tema"]["invertir"]),
        },
        "fijo": {"color": _color(f.get("color"), d["fijo"]["color"])},
        "degradado": {
            "desde": _color(gr.get("desde"), d["degradado"]["desde"]),
            "hasta": _color(gr.get("hasta"), d["degradado"]["hasta"]),
        },
        "efectos": {k: v for k, v in efectos.items() if isinstance(v, dict)},
    }


def _valor(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(round(v, 4))
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        return "[" + ", ".join(_valor(x) for x in v) + "]"
    raise TypeError(f"valor no serializable: {v!r}")


def serializar(cfg):
    lineas = []

    def tabla(prefijo, datos):
        for k, v in datos.items():
            if not isinstance(v, dict):
                lineas.append(f"{k} = {_valor(v)}")
        for k, v in datos.items():
            if isinstance(v, dict) and (v or not prefijo):
                if lineas:
                    lineas.append("")
                lineas.append(f"[{prefijo}{k}]")
                tabla(f"{prefijo}{k}.", v)

    tabla("", cfg)
    return "\n".join(lineas) + "\n"


def guardar(cfg):
    os.makedirs(os.path.dirname(rutas.CONFIG), exist_ok=True)
    tmp = f"{rutas.CONFIG}.tmp.{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(serializar(cfg))
    os.replace(tmp, rutas.CONFIG)


def _brillo_legado():
    try:
        with open(rutas.BRILLO_LEGADO) as f:
            return _entero(f.read().strip(), 0, 100, 100)
    except OSError:
        return None


def cargar():
    try:
        with open(rutas.CONFIG, "rb") as f:
            return validar(tomllib.load(f))
    except FileNotFoundError:
        cfg = copy.deepcopy(DEFECTOS)
        legado = _brillo_legado()
        if legado is not None:
            cfg["general"]["brillo"] = legado
        return cfg


def asegurar():
    if not os.path.exists(rutas.CONFIG):
        guardar(cargar())
    return cargar()


def actualizar(modificar):
    os.makedirs(os.path.dirname(rutas.CONFIG), exist_ok=True)
    with open(rutas.CONFIG + ".lock", "w") as cerrojo:
        fcntl.flock(cerrojo, fcntl.LOCK_EX)
        cfg = cargar()
        modificar(cfg)
        cfg = validar(cfg)
        guardar(cfg)
        return cfg


def restaurar():
    return actualizar(lambda cfg: (cfg.clear(), cfg.update(copy.deepcopy(DEFECTOS))))


def obtener(cfg, ruta):
    nodo = cfg
    for parte in ruta.split("."):
        if not isinstance(nodo, dict) or parte not in nodo:
            raise KeyError(ruta)
        nodo = nodo[parte]
    return nodo
