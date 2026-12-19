import os

HOME = os.path.expanduser("~")
CONFIG = os.environ.get("K55_CONFIG", f"{HOME}/.config/k55/config.toml")
TEMA = os.environ.get("K55_TEMA", f"{HOME}/.local/state/omarchy/current/theme/colors.toml")
BRILLO_LEGADO = os.environ.get("K55_BRILLO_LEGADO", f"{HOME}/.config/k55-theme/brillo")
RUNTIME = os.environ.get(
    "K55_RUNTIME",
    os.path.join(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"), "k55"),
)
ESTADO = os.path.join(RUNTIME, "estado.json")
SERVICIO = "k55-theme.service"
