import copy
import json
import os
import signal
import time
import tomllib
import traceback

from . import colores, config, efectos, proto, rutas
from .contexto import Contexto

POLL = 0.25
REFRESCO = 10.0
PUBLICAR = 5.0
FPS_MAX = 30
SALTO_REANUDACION = 2.0
REINTENTOS_PERMISO = 6


def log(mensaje):
    print(mensaje, flush=True)


def sello(ruta):
    try:
        s = os.stat(ruta)
    except OSError:
        return None
    return (s.st_mtime_ns, s.st_ino, s.st_size)


def desfase_suspension():
    return time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()


class Demonio:
    def __init__(self, teclado=None, reloj=time.monotonic, desfase=desfase_suspension):
        self.teclado = teclado or proto.Teclado()
        self.reloj = reloj
        self.desfase = desfase
        self.parar = False
        self.cfg = self._cargar_config_inicial()
        self.tema = None
        self.sello_cfg = sello(rutas.CONFIG)
        self.sello_tema = None
        self.sucio = True
        self.hw_enviado = False
        self.ultimo_envio = -REFRESCO
        self.proximo_frame = 0.0
        self.proximo_intento = 0.0
        self.reintento = 0.0
        self.ultimo_tick = reloj()
        self.fase = 0.0
        self.frames = 0
        self.fallos = 0
        self.colores_actuales = []
        self.modo_desconocido = None
        self.efecto_roto = None
        self.intentos_permiso = 0
        self.ultima_clave = None
        self.ultima_publicacion = -PUBLICAR
        self.desfase_previo = desfase()
        self._leer_tema()

    def _cargar_config_inicial(self):
        try:
            return config.asegurar()
        except (tomllib.TOMLDecodeError, OSError) as error:
            log(f"config.toml ilegible ({error}); uso los valores por defecto")
            return copy.deepcopy(config.DEFECTOS)

    def _leer_tema(self):
        self.sello_tema = sello(rutas.TEMA)
        try:
            self.tema = colores.cargar_tema()
        except (OSError, tomllib.TOMLDecodeError) as error:
            log(f"colors.toml del tema ilegible ({error}); mantengo los colores anteriores")
            return False
        return True

    def vigilar_cambios(self):
        s = sello(rutas.CONFIG)
        if s is not None and s != self.sello_cfg:
            self.sello_cfg = s
            try:
                self.cfg = config.cargar()
            except (tomllib.TOMLDecodeError, OSError) as error:
                log(f"config.toml ilegible ({error}); mantengo la configuración anterior")
            else:
                g = self.cfg["general"]
                log(f"configuración recargada: modo={g['modo']} brillo={g['brillo']} hardware={g['hardware']}")
                self.sucio = True
        s = sello(rutas.TEMA)
        if s is not None and s != self.sello_tema:
            if self._leer_tema():
                log("tema recargado")
                self.sucio = True

    def vigilar_reanudacion(self, ahora):
        actual = self.desfase()
        salto = actual - self.desfase_previo > SALTO_REANUDACION
        self.desfase_previo = actual
        if salto:
            log("reanudado tras suspensión: reinicializo el teclado")
            self.desconectar(ahora, "suspensión", silencioso=True)
            self.proximo_intento = 0.0
            self.ultimo_tick = ahora

    def desconectar(self, ahora, motivo, silencioso=False):
        if self.teclado.conectado and not silencioso:
            log(f"teclado desconectado ({motivo})")
        self.teclado.cerrar()
        self.hw_enviado = False
        self.sucio = True
        self.proximo_intento = ahora + 1.0

    def efecto_actual(self):
        registro = efectos.cargar()
        nombre = self.cfg["general"]["modo"]
        if nombre not in registro:
            if nombre != self.modo_desconocido:
                log(f"modo desconocido {nombre!r}; uso 'tema'")
                self.modo_desconocido = nombre
            nombre = "tema"
        return registro[nombre]

    def _renderizar(self, ef):
        ctx = Contexto(self.cfg, self.tema, self.fase)
        try:
            base = ef.render(ctx)
            if len(base) != proto.COLUMNAS:
                raise ValueError(f"el efecto devolvió {len(base)} colores")
        except Exception:
            if self.efecto_roto != ef.nombre:
                self.efecto_roto = ef.nombre
                log(f"el efecto {ef.nombre} falló, uso 'tema':\n{traceback.format_exc()}")
            base = efectos.cargar()["tema"].render(ctx)
        self.colores_actuales = base
        return colores.escalar(base, self.cfg["general"]["brillo"])

    def servir(self, ahora):
        tk = self.teclado
        if not tk.conectado:
            if ahora < self.proximo_intento:
                return
            try:
                encontrado = tk.conectar()
            except PermissionError as error:
                self.intentos_permiso += 1
                if self.intentos_permiso == REINTENTOS_PERMISO:
                    log(f"sin permiso para abrir el teclado ({error}); si no se resuelve solo, ¿falta la regla udev?")
                espera = 0.5 if self.intentos_permiso < REINTENTOS_PERMISO else 5.0
                self.proximo_intento = ahora + espera
                return
            if not encontrado:
                self.proximo_intento = ahora + 1.0
                return
            self.intentos_permiso = 0
            log(f"teclado conectado en {tk.nodo}")
            self.sucio = True
            self.hw_enviado = False
        if self.cfg["general"]["hardware"]:
            if not self.hw_enviado:
                tk.modo_hardware()
                self.hw_enviado = True
                log("modo hardware: el teclado usa su efecto interno")
            return
        if self.hw_enviado:
            self.hw_enviado = False
            tk.listo = False
            self.sucio = True
        if not tk.listo:
            if ahora < self.reintento:
                return
            if not tk.iniciar_software():
                self.fallos += 1
                self.reintento = ahora + 1.0
                return
            log("modo software iniciado")
            self.sucio = True
            self.ultimo_tick = ahora
        ef = self.efecto_actual()
        toca_animar = ef.animado and ahora >= self.proximo_frame
        if not (self.sucio or toca_animar or ahora - self.ultimo_envio >= REFRESCO):
            return
        if ef.animado:
            dt = min(0.5, max(0.0, ahora - self.ultimo_tick))
            self.fase += dt * self.cfg["general"]["velocidad"] / 50
        self.ultimo_tick = ahora
        if tk.enviar(self._renderizar(ef)):
            self.ultimo_envio = ahora
            self.sucio = False
            self.frames += 1
            self.proximo_frame = ahora + 1.0 / self.fps()
        else:
            self.fallos += 1
            tk.listo = False
            self.reintento = ahora + 0.5
            log(f"fotograma rechazado (estado {tk.ultimo_estado}); reinicializo")

    def paso(self):
        ahora = self.reloj()
        self.vigilar_cambios()
        self.vigilar_reanudacion(ahora)
        try:
            self.servir(ahora)
        except OSError as error:
            self.desconectar(ahora, f"error de E/S: {error}")
        self.publicar(ahora)

    def fps(self):
        return max(1, min(FPS_MAX, self.cfg["general"]["fps"]))

    def espera(self):
        tk = self.teclado
        if tk.conectado and tk.listo and not self.cfg["general"]["hardware"]:
            if self.efecto_actual().animado:
                return max(0.005, min(POLL, self.proximo_frame - self.reloj()))
        return POLL

    def publicar(self, ahora, final=False):
        tk = self.teclado
        ef = self.efecto_actual()
        g = self.cfg["general"]
        estado = {
            "version": 1,
            "activo": not final,
            "pid": os.getpid(),
            "conectado": tk.conectado,
            "nodo": tk.nodo,
            "listo": tk.listo,
            "hardware": g["hardware"],
            "modo": ef.nombre,
            "etiqueta": ef.etiqueta,
            "animado": ef.animado,
            "brillo": g["brillo"],
            "velocidad": g["velocidad"],
            "colores": [] if ef.animado else [colores.rgb_hex(c) for c in self.colores_actuales],
            "ultimo_estado": tk.ultimo_estado,
        }
        clave = json.dumps(estado, sort_keys=True)
        if not final and clave == self.ultima_clave and ahora - self.ultima_publicacion < PUBLICAR:
            return
        self.ultima_clave = clave
        self.ultima_publicacion = ahora
        estado.update(fotogramas=self.frames, fallos=self.fallos, actualizado=time.time())
        try:
            os.makedirs(rutas.RUNTIME, exist_ok=True)
            tmp = f"{rutas.ESTADO}.tmp"
            with open(tmp, "w") as f:
                json.dump(estado, f)
            os.replace(tmp, rutas.ESTADO)
        except OSError:
            pass

    def cerrar(self):
        tk = self.teclado
        if tk.conectado:
            try:
                tk.modo_hardware()
            except OSError:
                pass
            tk.cerrar()
        self.publicar(self.reloj(), final=True)
        log("demonio detenido; el teclado vuelve a su efecto interno")

    def ejecutar(self):
        for senal in (signal.SIGTERM, signal.SIGINT):
            signal.signal(senal, lambda *_: setattr(self, "parar", True))
        efectos.cargar()
        log(f"demonio iniciado (modos: {', '.join(sorted(efectos.REGISTRO))})")
        while not self.parar:
            self.paso()
            time.sleep(self.espera())
        self.cerrar()
