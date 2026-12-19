import json
import subprocess
import time

from . import config, efectos, proto, rutas


def leer_demonio():
    try:
        with open(rutas.ESTADO) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def servicio_activo():
    r = subprocess.run(
        ["systemctl", "--user", "is-active", rutas.SERVICIO],
        capture_output=True, text=True,
    )
    return r.stdout.strip() == "active"


def recoger():
    cfg = config.cargar()
    g = cfg["general"]
    nodo = proto.buscar_nodo()
    servicio = servicio_activo()
    est = leer_demonio()
    vivo = bool(est and est.get("activo") and time.time() - est.get("actualizado", 0) < 15)
    modo = efectos.cargar().get(g["modo"])
    return {
        "teclado_detectado": nodo is not None,
        "nodo": nodo,
        "servicio_activo": servicio,
        "demonio_responde": vivo,
        "conectado": bool(vivo and est.get("conectado")),
        "hardware": g["hardware"],
        "modo": g["modo"],
        "etiqueta": modo.etiqueta if modo else g["modo"],
        "animado": bool(modo and modo.animado),
        "brillo": g["brillo"],
        "velocidad": g["velocidad"],
        "ultimo_estado": est.get("ultimo_estado") if vivo else None,
        "fotogramas": est.get("fotogramas") if vivo else None,
        "fallos": est.get("fallos") if vivo else None,
    }


def formatear(d):
    lineas = ["Teclado:   " + (f"detectado en {d['nodo']}" if d["nodo"] else "no detectado (¿desenchufado?)")]
    lineas.append("Servicio:  " + ("en marcha" if d["servicio_activo"] else "parado"))
    if d["servicio_activo"] and not d["demonio_responde"]:
        lineas.append("Demonio:   sin respuesta (estado.json desactualizado)")
    if d["hardware"]:
        lineas.append("Modo:      hardware (efecto interno del teclado)")
    else:
        lineas.append(f"Modo:      {d['etiqueta']}")
    lineas.append(f"Brillo:    {d['brillo']} %")
    if d["animado"] and not d["hardware"]:
        lineas.append(f"Velocidad: {d['velocidad']}")
    if d["demonio_responde"]:
        lineas.append(
            f"Respuesta: estado {d['ultimo_estado']} (0 = correcto), "
            f"{d['fotogramas']} fotogramas, {d['fallos']} fallos"
        )
    return "\n".join(lineas)
