#!/bin/bash
set -euo pipefail

AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DESTINO="${K55_DESTINO:-$HOME/.local/share/k55}"
BIN="$HOME/.local/bin"
UNIDADES="$HOME/.config/systemd/user"
SERVICIO="k55-theme.service"
REGLA_UDEV="/etc/udev/rules.d/70-k55-core-tkl.rules"

CON_SERVICIO=1
for arg in "$@"; do
  case "$arg" in
    --sin-servicio) CON_SERVICIO=0 ;;
    -h | --help)
      cat <<'AYUDA'
Uso: ./install.sh [--sin-servicio]
  --sin-servicio  no instala ni reinicia el servicio de systemd
AYUDA
      exit 0
      ;;
    *) echo "opción desconocida: $arg" >&2; exit 2 ;;
  esac
done

paso() { printf '\033[1m==> %s\033[0m\n' "$*"; }
aviso() { printf '   AVISO: %s\n' "$*" >&2; }

copiar_codigo() {
  paso "Copiando el código a $DESTINO"
  mkdir -p "$DESTINO/bin" "$DESTINO/copias" "$BIN"
  rm -rf "$DESTINO/k55"
  cp -r "$AQUI/k55" "$DESTINO/k55"
  find "$DESTINO/k55" -name __pycache__ -type d -prune -exec rm -rf {} +
  install -m 755 "$AQUI/bin/k55" "$DESTINO/bin/k55"
}

guardar_original() {
  local ruta="$1" nombre="$2"
  if [[ -f $ruta && ! -L $ruta && ! -e "$DESTINO/copias/$nombre.orig" ]]; then
    cp -p "$ruta" "$DESTINO/copias/$nombre.orig"
    echo "   copia de seguridad: $DESTINO/copias/$nombre.orig"
  fi
}

enlazar_ejecutable() {
  paso "Enlazando k55 en $BIN"
  ln -sf "$DESTINO/bin/k55" "$BIN/k55"
  case ":$PATH:" in
    *":$BIN:"*) ;;
    *) aviso "$BIN no está en tu PATH" ;;
  esac
}

instalar_servicio() {
  paso "Instalando el servicio de usuario $SERVICIO"
  mkdir -p "$UNIDADES"
  guardar_original "$UNIDADES/$SERVICIO" "$SERVICIO"
  install -m 644 "$AQUI/systemd/$SERVICIO" "$UNIDADES/$SERVICIO"
  systemctl --user daemon-reload
  systemctl --user enable "$SERVICIO" >/dev/null 2>&1
  systemctl --user restart "$SERVICIO"
  sleep 1
  if systemctl --user is-active --quiet "$SERVICIO"; then
    echo "   servicio en marcha"
  else
    aviso "el servicio no arrancó; mira: journalctl --user -u $SERVICIO"
  fi
}

avisar_udev() {
  if [[ -f $REGLA_UDEV ]]; then
    return
  fi
  paso "Falta la regla udev (necesita sudo, no la instalo yo)"
  cat <<EOF
   sudo install -m 644 "$AQUI/udev/70-k55-core-tkl.rules" $REGLA_UDEV
   sudo udevadm control --reload && sudo udevadm trigger --subsystem-match=hidraw
EOF
}

copiar_codigo
enlazar_ejecutable
avisar_udev
if ((CON_SERVICIO)); then
  instalar_servicio
fi
paso "Hecho. Prueba: k55 estado"
