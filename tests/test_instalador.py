import os
import shutil
import stat
import subprocess
import tempfile
import unittest

from entorno import RAIZ

UNIDAD_ORIGINAL = "[Service]\nExecStart=/usr/bin/otra-cosa\n"
FALSO_SYSTEMCTL = '#!/bin/bash\necho "systemctl $*" >> "$K55_REGISTRO"\nexit 0\n'


class PruebasInstalador(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="k55-inst-")
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.home = os.path.join(self.dir, "home")
        self.falsos = os.path.join(self.dir, "falsos")
        self.registro = os.path.join(self.dir, "registro.txt")
        os.makedirs(self.falsos)
        open(self.registro, "w").close()
        ruta = os.path.join(self.falsos, "systemctl")
        with open(ruta, "w") as f:
            f.write(FALSO_SYSTEMCTL)
        os.chmod(ruta, os.stat(ruta).st_mode | stat.S_IXUSR)
        self.env = {
            **os.environ,
            "HOME": self.home,
            "PATH": f"{self.falsos}:{os.environ['PATH']}",
            "K55_REGISTRO": self.registro,
        }
        self.env.pop("K55_DESTINO", None)
        self.escribir(".config/systemd/user/k55-theme.service", UNIDAD_ORIGINAL)

    def ruta(self, relativa):
        return os.path.join(self.home, relativa)

    def escribir(self, relativa, texto):
        ruta = self.ruta(relativa)
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "w") as f:
            f.write(texto)

    def leer(self, relativa):
        with open(self.ruta(relativa)) as f:
            return f.read()

    def correr(self, script, *args):
        r = subprocess.run(["bash", os.path.join(RAIZ, script), *args], env=self.env, capture_output=True, text=True, cwd=self.dir)
        self.assertEqual(r.returncode, 0, f"{script}: {r.stdout}\n{r.stderr}")
        return r.stdout + r.stderr

    def llamadas(self):
        with open(self.registro) as f:
            return f.read().splitlines()

    def test_instalacion_completa(self):
        self.correr("install.sh")
        destino = self.ruta(".local/share/k55")
        self.assertTrue(os.path.isfile(os.path.join(destino, "k55", "cli.py")))
        self.assertEqual(os.path.realpath(self.ruta(".local/bin/k55")), os.path.realpath(os.path.join(destino, "bin", "k55")))
        self.assertEqual(self.leer(".local/share/k55/copias/k55-theme.service.orig"), UNIDAD_ORIGINAL)
        self.assertIn("ExecStart=%h/.local/bin/k55 demonio", self.leer(".config/systemd/user/k55-theme.service"))
        llamadas = self.llamadas()
        self.assertIn("systemctl --user enable k55-theme.service", llamadas)
        self.assertIn("systemctl --user restart k55-theme.service", llamadas)

    def test_el_ejecutable_instalado_funciona(self):
        self.correr("install.sh", "--sin-servicio")
        r = subprocess.run([self.ruta(".local/bin/k55"), "--help"], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.assertIn("tema", r.stdout)
        self.assertEqual([l for l in self.llamadas() if "restart" in l], [])

    def test_instalar_dos_veces_no_pisa_la_copia_del_original(self):
        self.correr("install.sh")
        self.correr("install.sh")
        self.assertEqual(self.leer(".local/share/k55/copias/k55-theme.service.orig"), UNIDAD_ORIGINAL)
        self.assertEqual(len([l for l in self.llamadas() if l.endswith("restart k55-theme.service")]), 2)

    def test_desinstalar_deja_todo_como_estaba(self):
        self.correr("install.sh")
        self.escribir(".config/k55/config.toml", "[general]\nbrillo = 40\n")
        self.correr("uninstall.sh")
        self.assertEqual(self.leer(".config/systemd/user/k55-theme.service"), UNIDAD_ORIGINAL)
        for sobra in (".local/bin/k55", ".local/share/k55"):
            self.assertFalse(os.path.lexists(self.ruta(sobra)), sobra)
        self.assertTrue(os.path.exists(self.ruta(".config/k55/config.toml")))

    def test_purgar_borra_tambien_la_configuracion(self):
        self.correr("install.sh")
        self.escribir(".config/k55/config.toml", "[general]\nbrillo = 40\n")
        self.correr("uninstall.sh", "--purgar")
        self.assertFalse(os.path.exists(self.ruta(".config/k55")))

    def test_desinstalar_sin_original_elimina_la_unidad_propia(self):
        os.remove(self.ruta(".config/systemd/user/k55-theme.service"))
        self.correr("install.sh")
        self.correr("uninstall.sh")
        self.assertFalse(os.path.exists(self.ruta(".config/systemd/user/k55-theme.service")))

    def test_desinstalar_sin_haber_instalado_no_toca_una_unidad_ajena(self):
        salida = self.correr("uninstall.sh")
        self.assertEqual(self.leer(".config/systemd/user/k55-theme.service"), UNIDAD_ORIGINAL)
        self.assertIn("conservado", salida)
        self.assertEqual([l for l in self.llamadas() if "enable" in l], [])

    def test_desinstalar_dos_veces_no_borra_el_original_restaurado(self):
        self.correr("install.sh")
        self.correr("uninstall.sh")
        self.correr("uninstall.sh")
        self.assertEqual(self.leer(".config/systemd/user/k55-theme.service"), UNIDAD_ORIGINAL)


if __name__ == "__main__":
    unittest.main()
