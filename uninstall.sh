#!/bin/bash
set -euo pipefail

DESTINO="${K55_DESTINO:-$HOME/.local/share/k55}"
BIN="$HOME/.local/bin"
UNIDADES="$HOME/.config/systemd/user"
SERVICIO="k55-theme.service"
CONFIG="$HOME/.config/k55"

PURGAR=0
for arg in "$@"; do
  case "$arg" in
    --purgar) PURGAR=1 ;;
    -h | --help)
      echo "Uso: ./uninstall.sh [--purgar]   (--purgar borra también ~/.config/k55)"
      exit 0
      ;;
    *) echo "opción desconocida: $arg" >&2; exit 2 ;;
  esac
done

paso() { printf '\033[1m==> %s\033[0m\n' "$*"; }

restaurar() {
  local ruta="$1" nombre="$2" marca="$3"
  if [[ -f "$DESTINO/copias/$nombre.orig" ]]; then
    rm -f "$ruta"
    cp -p "$DESTINO/copias/$nombre.orig" "$ruta"
    echo "   restaurado $ruta"
    return 0
  elif [[ -L $ruta && $(readlink "$ruta") == "$DESTINO"/* ]] || { [[ -f $ruta && ! -L $ruta ]] && grep -q "$marca" "$ruta"; }; then
    rm -f "$ruta"
    echo "   eliminado $ruta"
  else
    echo "   conservado $ruta (no es de este programa)"
  fi
  return 1
}

paso "Parando el servicio"
systemctl --user disable --now "$SERVICIO" >/dev/null 2>&1 || true

paso "Quitando el ejecutable y el servicio (restaurando tus originales si existen)"
rm -f "$BIN/k55"
REACTIVAR=0
restaurar "$UNIDADES/$SERVICIO" "$SERVICIO" "k55 demonio" && REACTIVAR=1
systemctl --user daemon-reload

if ((REACTIVAR)); then
  systemctl --user enable --now "$SERVICIO" >/dev/null 2>&1 || true
  echo "   servicio original reactivado"
fi

paso "Borrando $DESTINO"
rm -rf "$DESTINO"

if ((PURGAR)); then
  paso "Borrando $CONFIG"
  rm -rf "$CONFIG"
else
  echo "   (se conserva $CONFIG; usa --purgar para borrarlo)"
fi
paso "Hecho"
