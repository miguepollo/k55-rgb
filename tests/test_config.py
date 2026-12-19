import copy
import os
import tomllib
import unittest

from entorno import Entorno
from k55 import config, rutas


class PruebasConfig(Entorno):
    def test_serializar_y_leer_devuelve_lo_mismo(self):
        cfg = copy.deepcopy(config.DEFECTOS)
        cfg["efectos"]["onda"] = {"color": "#00ff00", "ancho": 0.5}
        cfg["general"]["modo"] = "ñandú \"raro\""
        leido = tomllib.loads(config.serializar(cfg))
        self.assertEqual(config.validar(leido), config.validar(cfg))
        self.assertEqual(leido["efectos"]["onda"]["ancho"], 0.5)

    def test_validar_acota_y_corrige(self):
        cfg = config.validar({
            "general": {"brillo": 250, "velocidad": -3, "hardware": "si"},
            "tema": {"sat": "x", "piso": 9, "segundo": "color5"},
            "fijo": {"color": "nada"},
        })
        self.assertEqual(cfg["general"]["brillo"], 100)
        self.assertEqual(cfg["general"]["velocidad"], 1)
        self.assertIs(cfg["general"]["hardware"], False)
        self.assertEqual(cfg["tema"]["sat"], 1.5)
        self.assertEqual(cfg["tema"]["piso"], 1)
        self.assertEqual(cfg["tema"]["segundo"], config.DEFECTOS["tema"]["segundo"])
        self.assertEqual(cfg["fijo"]["color"], "#ff0000")

    def test_colores_se_normalizan(self):
        self.assertEqual(config.normalizar_color("ABC"), "#aabbcc")
        self.assertEqual(config.normalizar_color("#FF8800"), "#ff8800")
        with self.assertRaises(ValueError):
            config.normalizar_color("12345")

    def test_migra_el_brillo_antiguo_sin_borrarlo(self):
        os.makedirs(os.path.dirname(rutas.BRILLO_LEGADO))
        with open(rutas.BRILLO_LEGADO, "w") as f:
            f.write("35\n")
        cfg = config.asegurar()
        self.assertEqual(cfg["general"]["brillo"], 35)
        self.assertTrue(os.path.exists(rutas.CONFIG))
        self.assertTrue(os.path.exists(rutas.BRILLO_LEGADO))
        self.assertEqual(config.cargar()["general"]["brillo"], 35)

    def test_actualizar_es_atomico_y_conserva_el_resto(self):
        config.asegurar()
        config.actualizar(lambda c: c["general"].update(brillo=40))
        config.actualizar(lambda c: c["fijo"].update(color="#00ff00"))
        cfg = config.cargar()
        self.assertEqual(cfg["general"]["brillo"], 40)
        self.assertEqual(cfg["fijo"]["color"], "#00ff00")
        self.assertEqual(
            [f for f in os.listdir(os.path.dirname(rutas.CONFIG)) if ".tmp" in f], []
        )

    def test_restaurar(self):
        config.actualizar(lambda c: c["general"].update(brillo=10, modo="fijo"))
        config.restaurar()
        self.assertEqual(config.cargar(), config.DEFECTOS)

    def test_obtener(self):
        cfg = config.cargar()
        self.assertEqual(config.obtener(cfg, "general.brillo"), 100)
        with self.assertRaises(KeyError):
            config.obtener(cfg, "general.nada")


class PruebasNumerosCanonicos(Entorno):
    def test_los_limites_se_guardan_siempre_como_decimales(self):
        for campo, valor, texto in (("piso", 0, "piso = 0.0"), ("piso", 1, "piso = 1.0"), ("sat", 0, "sat = 0.0"), ("sat", 4, "sat = 4.0"), ("sat", 99, "sat = 4.0")):
            config.actualizar(lambda c: c["tema"].update({campo: valor}))
            with open(config.rutas.CONFIG) as f:
                self.assertIn(texto, f.read(), f"{campo}={valor}")
            self.assertIsInstance(config.cargar()["tema"][campo], float)


if __name__ == "__main__":
    unittest.main()
