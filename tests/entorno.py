import os
import shutil
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from k55 import rutas

TEMA_EJEMPLO = """accent = "#ad2222"
color4 = "#ad2222"
color5 = "#c3c8d0"
magenta = "#c3c8d0"
blue = "#ad2222"
mode = "dark"
"""


class Entorno(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="k55-test-")
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        previos = {k: getattr(rutas, k) for k in ("CONFIG", "TEMA", "BRILLO_LEGADO", "RUNTIME", "ESTADO")}
        self.addCleanup(lambda: [setattr(rutas, k, v) for k, v in previos.items()])
        rutas.CONFIG = os.path.join(self.dir, "config", "config.toml")
        rutas.TEMA = os.path.join(self.dir, "colors.toml")
        rutas.BRILLO_LEGADO = os.path.join(self.dir, "legado", "brillo")
        rutas.RUNTIME = os.path.join(self.dir, "run")
        rutas.ESTADO = os.path.join(rutas.RUNTIME, "estado.json")
        self.escribir_tema(TEMA_EJEMPLO)

    def escribir_tema(self, texto):
        tmp = rutas.TEMA + ".tmp"
        with open(tmp, "w") as f:
            f.write(texto)
        os.replace(tmp, rutas.TEMA)
