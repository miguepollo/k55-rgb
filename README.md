# k55-rgb

Control de la iluminación del **Corsair K55 CORE TKL** (USB `1b1c:2b20`) en Linux, sin iCUE y sin librerías: el protocolo HID está implementado a mano a partir de capturas de USB.

Un demonio de usuario (`k55-theme.service`) es el único que habla con el teclado. La línea de comandos `k55` solo edita `~/.config/k55/config.toml`, y el demonio reacciona en menos de un segundo.

Requisitos: Linux con systemd (servicio de usuario), udev y Python 3.11 o superior. Solo biblioteca estándar.

## Qué hace

- Degradado sincronizado con un fichero de colores de tema (por defecto el de Omarchy).
- Color fijo, degradado de dos colores, apagado.
- Efectos animados: arcoíris, onda, respiración, degradado del tema en movimiento.
- Brillo, velocidad de los efectos y ajustes del degradado del tema (acento, segundo color, saturación, saturación mínima, invertir).
- Volver al efecto interno del teclado (modo hardware) y al control por software.
- Se recupera solo al desenchufar y enchufar, y al reanudar tras suspender. Al parar el servicio deja el teclado en su efecto interno.

## Instalar

```bash
./install.sh
```

Es idempotente: copia el código a `~/.local/share/k55`, enlaza `k55` en `~/.local/bin` e instala y arranca el servicio de usuario. La copia de tu unidad anterior, si había, queda en `~/.local/share/k55/copias/`. Opción: `--sin-servicio`.

Hace falta una regla udev para que tu usuario pueda abrir el `hidraw` del teclado (el instalador te dice el comando si falta):

```bash
sudo install -m 644 udev/70-k55-core-tkl.rules /etc/udev/rules.d/
sudo udevadm control --reload && sudo udevadm trigger --subsystem-match=hidraw
```

## Desinstalar

```bash
./uninstall.sh            # conserva ~/.config/k55
./uninstall.sh --purgar   # lo borra también
```

Solo borra lo que es suyo: restaura tu unidad original si había copia y deja en paz cualquier fichero ajeno.

## Uso

| Comando | Qué hace |
|---|---|
| `k55 estado [--json]` | modo, brillo, servicio y conexión |
| `k55 brillo [N\|+N\|-N]` | brillo 0-100 |
| `k55 modo [nombre] [colores…]` | sin argumentos lista los modos; `k55 modo fijo ff8800`, `k55 modo degradado ff0000 0000ff`, `k55 modo onda` |
| `k55 velocidad [N\|+N\|-N]` | velocidad de los efectos 1-100 |
| `k55 tema [campo valor]` | `acento`, `segundo` (clave de color del tema o `auto`), `sat` 0-4, `piso` 0-1, `invertir sí\|no\|alternar`, `restaurar` |
| `k55 hardware` / `k55 software` | efecto interno del teclado / control por software |
| `k55 bench` | mide los fps máximos que acepta el teclado (para el servicio un momento) |
| `k55 reiniciar` / `k55 restaurar` | reinicia el servicio / ajustes por defecto |

**Configuración** en `~/.config/k55/config.toml` (se crea sola). Claves sin comando propio:

- `general.fps` (por defecto 20, tope duro 30).
- `efectos.<nombre>.color`: color de `onda` y `respiracion`, `"tema"` o `"#rrggbb"`.

**Fichero de tema.** El modo `tema` y los efectos que usan el acento leen un TOML con claves de color (`accent = "#rrggbb"`, `color4`, `color5`, `magenta`, `blue`…). Por defecto es `~/.local/state/omarchy/current/theme/colors.toml`, el de Omarchy, y se recarga solo cuando cambia. En otro sistema apúntalo a tu fichero:

```bash
systemctl --user edit k55-theme.service
```

```ini
[Service]
Environment=K55_TEMA=/ruta/a/tus/colores.toml
```

Sin fichero de tema se usa un degradado azul → violeta de respaldo.

## Añadir un efecto

Un fichero en `k55/efectos/` con una función que recibe el contexto y devuelve 8 colores RGB (de izquierda a derecha; el demonio aplica el brillo):

```python
from . import efecto


@efecto("mi_efecto", "Mi efecto", animado=True)
def mi_efecto(ctx):
    nivel = (ctx.fase % 1.0)
    base = ctx.color_efecto("mi_efecto")
    return [tuple(round(v * nivel) for v in base)] * ctx.columnas
```

`ctx.fase` crece con el tiempo a la velocidad elegida (no leas el reloj), `ctx.tema` son los colores del tema, `ctx.cfg` la configuración y `ctx.ajustes("mi_efecto")` sus ajustes propios. Se activa con `k55 modo mi_efecto`. Un efecto que lance una excepción no tumba el demonio: se muestra el modo del tema y se registra el error.

## Protocolo

Interfaz HID 1 (el `hidraw` cuyo `HID_ID` termina en `00001B1C:00002B20` y `HID_PHYS` en `/input1`). Paquetes de 64 bytes, rellenados con ceros. Respuesta: `00 <comando> <estado> …`, con estado `00` = correcto.

| Paquete | Qué hace | Origen |
|---|---|---|
| `08 02 <prop>` | leer una propiedad | capturas |
| `08 01 03 00 02` | modo software | capturas |
| `08 01 03 00 01` | modo hardware (efecto interno) | capturas |
| `08 0d 00 22 00` | abrir el recurso de iluminación | capturas |
| `08 06 00 1d 00 00 00 12 00 00 00 00` + 8×RGB | fotograma: 8 columnas, el firmware interpola | capturas |

En modo software el teclado apaga las luces si pasan unos 60 s sin fotograma: el demonio reenvía el último cada 10 s. Medido en un K55 real: de 5 a 30 fps sin anomalías, con ~3 ms de ida y vuelta por fotograma.

**No se envía nada más.** Sin verificar y por eso no incluidos: velocidad de sondeo (propiedad `0x01`), brillo por hardware (`0x02`), iluminación por tecla y la propiedad `0x4a` que iCUE escribe al arrancar. Para añadir cualquiera hay que capturar antes cómo lo hace iCUE:

```bash
sudo modprobe usbmon
sudo tshark -i usbmon1 -w - > captura.pcapng
```

(con iCUE en una máquina virtual con el teclado, cambiando solo ese ajuste).

## Si el teclado se porta raro

1. `k55 hardware` (devuelve el control al teclado) o `systemctl --user restart k55-theme`.
2. Desenchufar y enchufar.
3. Mantener **ESC** pulsada 2 s mientras se enchufa.

## Integración con Omarchy

Si usas Omarchy, [k55-rgb-omarchy](https://github.com/miguepollo/k55-rgb-omarchy) añade un icono en la barra y un menú «Teclado K55» para controlar todo esto sin abrir la terminal. Necesita este programa instalado.

## Desarrollo

```bash
python3 -m unittest discover -s tests
```

Las pruebas usan un teclado y un reloj simulados; el instalador se prueba en un `HOME` falso.

```
k55/            demonio, protocolo, config, colores, CLI
k55/efectos/    un fichero por efecto
systemd/        unidad del servicio
udev/           regla de acceso al hidraw
```

## Licencia

MIT. Ver [LICENSE](LICENSE).
