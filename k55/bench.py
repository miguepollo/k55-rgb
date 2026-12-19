import subprocess
import time

from . import proto, rutas

PASOS = [5, 10, 15, 20, 25, 30]
SEGUNDOS = 6.0
PAUSA = 1.5
FONDO = (0, 0, 30)
BARRA = (200, 200, 200)
RTT_MAXIMO = 0.050


def patron(t):
    pos = (t * 4.0) % (proto.COLUMNAS + 4) - 2
    colores = []
    for i in range(proto.COLUMNAS):
        k = max(0.0, 1 - abs(i - pos) / 1.5)
        colores.append(tuple(round(f + (b - f) * k) for f, b in zip(FONDO, BARRA)))
    return colores


def percentil(valores, p):
    orden = sorted(valores)
    return orden[min(len(orden) - 1, int(len(orden) * p))]


def medir(teclado, fps, segundos):
    periodo = 1.0 / fps
    total = int(fps * segundos)
    rtts = []
    problema = None
    inicio = time.monotonic()
    for k in range(total):
        espera = inicio + k * periodo - time.monotonic()
        if espera > 0:
            time.sleep(espera)
        t0 = time.monotonic()
        resp = teclado.intercambio(proto.fotograma(patron(t0 - inicio)))
        rtt = time.monotonic() - t0
        if resp is None:
            problema = f"sin respuesta en el fotograma {k + 1}"
            break
        if not proto.correcto(resp, 0x06):
            problema = f"estado {resp[2]:#04x} en el fotograma {k + 1}"
            break
        rtts.append(rtt)
    fin = time.monotonic()
    if rtts and not problema and percentil(rtts, 0.99) > RTT_MAXIMO:
        problema = f"latencia alta (p99 {percentil(rtts, 0.99) * 1000:.0f} ms)"
    logrado = len(rtts) / (fin - inicio) if fin > inicio else 0.0
    if not problema and logrado < fps * 0.9:
        problema = f"solo se lograron {logrado:.1f} fps"
    return {
        "fps": fps,
        "enviados": len(rtts),
        "logrado": logrado,
        "rtt_medio": sum(rtts) / len(rtts) * 1000 if rtts else 0.0,
        "rtt_p99": percentil(rtts, 0.99) * 1000 if rtts else 0.0,
        "rtt_max": max(rtts) * 1000 if rtts else 0.0,
        "problema": problema,
    }


def servicio_activo():
    r = subprocess.run(["systemctl", "--user", "is-active", rutas.SERVICIO], capture_output=True, text=True)
    return r.stdout.strip() == "active"


def ejecutar(maximo=None):
    pasos = [p for p in PASOS if maximo is None or p <= maximo]
    estaba = servicio_activo()
    if estaba:
        print("parando el servicio para tener el teclado en exclusiva…", flush=True)
        subprocess.run(["systemctl", "--user", "stop", rutas.SERVICIO], check=True)
        time.sleep(1.0)
    teclado = proto.Teclado()
    buenos = []
    try:
        if not teclado.conectar():
            print("teclado no encontrado")
            return 1
        if not teclado.iniciar_software():
            print("el teclado no aceptó el modo software; no sigo")
            return 1
        print(f"sondeando {pasos} fps, {SEGUNDOS:.0f} s cada uno (barra blanca de izquierda a derecha)\n", flush=True)
        for fps in pasos:
            print(f"== {fps} fps ==", flush=True)
            r = medir(teclado, fps, SEGUNDOS)
            print(
                f"   enviados {r['enviados']}  logrado {r['logrado']:.1f} fps  "
                f"RTT medio {r['rtt_medio']:.2f} ms  p99 {r['rtt_p99']:.2f} ms  máx {r['rtt_max']:.2f} ms",
                flush=True,
            )
            if r["problema"]:
                print(f"   ANOMALÍA: {r['problema']}; me detengo aquí", flush=True)
                break
            buenos.append(fps)
            time.sleep(PAUSA)
    finally:
        try:
            if teclado.conectado:
                teclado.modo_hardware()
        except OSError:
            pass
        teclado.cerrar()
        if estaba:
            subprocess.run(["systemctl", "--user", "start", rutas.SERVICIO])
            print("\nservicio reiniciado", flush=True)
    if buenos:
        print(f"\nmáximo sin anomalías: {buenos[-1]} fps")
    else:
        print("\nninguna velocidad fue limpia")
    return 0
