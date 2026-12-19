import argparse
import json
import subprocess
import sys

from . import acciones, bench, colores, config, efectos, estado, rutas


def _error(mensaje):
    print(f"k55: {mensaje}", file=sys.stderr)
    return 1


def cmd_demonio(args):
    from .daemon import Demonio

    Demonio().ejecutar()
    return 0


def cmd_estado(args):
    datos = estado.recoger()
    print(json.dumps(datos, ensure_ascii=False) if args.json else estado.formatear(datos))
    return 0


def _brillo_nuevo(actual, texto):
    texto = texto.strip()
    try:
        valor = float(texto)
    except ValueError:
        raise ValueError("el brillo debe ser un número 0-100, +N o -N")
    nuevo = actual + valor if texto[:1] in "+-" else valor
    return int(round(max(0, min(100, nuevo))))


def cmd_brillo(args):
    if args.valor is None:
        print(config.cargar()["general"]["brillo"])
        return 0
    try:
        resultado = {}

        def aplicar(cfg):
            cfg["general"]["brillo"] = _brillo_nuevo(cfg["general"]["brillo"], args.valor)
            resultado["n"] = cfg["general"]["brillo"]

        config.actualizar(aplicar)
    except ValueError as e:
        return _error(e)
    print(f"brillo {resultado['n']} %")
    return 0


def cmd_velocidad(args):
    if args.valor is None:
        print(config.cargar()["general"]["velocidad"])
        return 0
    try:
        resultado = {}

        def aplicar(cfg):
            actual = cfg["general"]["velocidad"]
            texto = args.valor.strip()
            valor = float(texto)
            nuevo = actual + valor if texto[:1] in "+-" else valor
            cfg["general"]["velocidad"] = int(round(max(1, min(100, nuevo))))
            resultado["n"] = cfg["general"]["velocidad"]

        config.actualizar(aplicar)
    except ValueError:
        return _error("la velocidad debe ser un número 1-100, +N o -N")
    print(f"velocidad {resultado['n']}")
    return 0


def cmd_modo(args):
    registro = efectos.cargar()
    if not args.nombre:
        actual = config.cargar()["general"]["modo"]
        for e in registro.values():
            print(f"{'*' if e.nombre == actual else ' '} {e.nombre:<12} {e.etiqueta}")
        return 0
    acciones.poner_modo(args.nombre, args.colores)
    print(f"modo {args.nombre}")
    return 0


def _texto_tema(valor):
    if isinstance(valor, bool):
        return "sí" if valor else "no"
    if isinstance(valor, list):
        return ", ".join(valor)
    return str(valor)


def _claves_del_tema():
    try:
        return set(colores.claves_de_color(colores.cargar_tema()))
    except (OSError, ValueError):
        return None


def cmd_tema(args):
    if not args.campo:
        ajustes = config.cargar()["tema"]
        for clave in acciones.CAMPOS_TEMA:
            print(f"{clave:<9} {_texto_tema(ajustes[clave])}")
        try:
            degradado = colores.degradado_tema(colores.cargar_tema(), ajustes)
        except (OSError, ValueError):
            degradado = []
        if degradado:
            print("degradado " + " ".join(colores.rgb_hex(c) for c in degradado))
        return 0
    cambios = acciones.poner_tema(args.campo, args.valor)
    for clave, valor in cambios.items():
        print(f"tema.{clave} = {_texto_tema(valor)}")
    existentes = _claves_del_tema()
    if existentes is not None:
        for clave in ("acento", "segundo"):
            nombres = cambios.get(clave, [])
            for nombre in [nombres] if isinstance(nombres, str) else nombres:
                if nombre not in existentes:
                    print(f"aviso: el tema actual no tiene «{nombre}»; se usará el color de respaldo", file=sys.stderr)
    return 0


def cmd_hardware(args):
    acciones.poner_hardware(True)
    print("modo hardware (efecto interno)")
    return 0


def cmd_software(args):
    acciones.poner_hardware(False)
    print("modo software")
    return 0


def cmd_bench(args):
    return bench.ejecutar(args.maximo)


def cmd_obtener(args):
    try:
        valor = config.obtener(config.cargar(), args.ruta)
    except KeyError:
        return _error(f"no existe {args.ruta}")
    print(",".join(map(str, valor)) if isinstance(valor, list) else str(valor).lower() if isinstance(valor, bool) else valor)
    return 0


def cmd_es(args):
    try:
        valor = config.obtener(config.cargar(), args.ruta)
    except KeyError:
        return 2
    actual = ",".join(map(str, valor)) if isinstance(valor, list) else str(valor).lower() if isinstance(valor, bool) else str(valor)
    return 0 if actual == args.valor else 1


def cmd_reiniciar(args):
    r = subprocess.run(["systemctl", "--user", "restart", rutas.SERVICIO])
    if r.returncode == 0:
        print("servicio reiniciado")
    return r.returncode


def cmd_restaurar(args):
    config.restaurar()
    print("ajustes restaurados a los valores por defecto")
    return 0


def construir():
    p = argparse.ArgumentParser(prog="k55", description="Control del Corsair K55 CORE TKL")
    sub = p.add_subparsers(dest="cmd", metavar="comando")

    def nuevo(nombre, ayuda, fn):
        s = sub.add_parser(nombre, help=ayuda, description=ayuda)
        s.set_defaults(fn=fn)
        return s

    nuevo("demonio", "ejecuta el demonio (lo usa el servicio de systemd)", cmd_demonio)
    s = nuevo("estado", "muestra el estado actual", cmd_estado)
    s.add_argument("--json", action="store_true", help="salida en JSON")
    s = nuevo("brillo", "muestra o cambia el brillo (0-100, +N, -N)", cmd_brillo)
    s.add_argument("valor", nargs="?")
    s = nuevo("velocidad", "muestra o cambia la velocidad de los efectos (1-100, +N, -N)", cmd_velocidad)
    s.add_argument("valor", nargs="?")
    s = nuevo("modo", "muestra o cambia el modo de iluminación", cmd_modo)
    s.add_argument("nombre", nargs="?")
    s.add_argument("colores", nargs="*", help="fijo: un color; degradado: desde y hasta")
    s = nuevo("tema", "muestra o cambia los ajustes del degradado del tema", cmd_tema)
    s.add_argument(
        "campo",
        nargs="?",
        choices=[*acciones.CAMPOS_TEMA, "restaurar"],
        help="acento y segundo (nombre de color del tema o «auto»), sat 0-4, piso 0-1, invertir sí|no|alternar",
    )
    s.add_argument("valor", nargs="?")
    nuevo("hardware", "el teclado vuelve a su efecto interno", cmd_hardware)
    nuevo("software", "vuelve al control por software", cmd_software)
    s = nuevo("obtener", "imprime un valor de la configuración (p. ej. general.brillo)", cmd_obtener)
    s.add_argument("ruta")
    s = nuevo("es", "código 0 si un valor de la configuración coincide", cmd_es)
    s.add_argument("ruta")
    s.add_argument("valor")
    s = nuevo("bench", "mide cuántos fotogramas por segundo acepta el teclado (para el servicio un momento)", cmd_bench)
    s.add_argument("--maximo", type=int, help="no pasar de estos fps")
    nuevo("reiniciar", "reinicia el servicio", cmd_reiniciar)
    nuevo("restaurar", "restaura los ajustes por defecto", cmd_restaurar)
    return p


def main(argv=None):
    p = construir()
    args = p.parse_args(argv)
    if not getattr(args, "fn", None):
        p.print_help()
        return 0
    try:
        return args.fn(args)
    except (OSError, ValueError) as e:
        return _error(e)
