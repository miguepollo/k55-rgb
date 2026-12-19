import copy
import unittest

from k55 import colores, config, efectos
from k55.contexto import Contexto

TEMA = {"accent": "#ad2222", "color5": "#c3c8d0", "magenta": "#c3c8d0", "color4": "#ad2222"}


def contexto(fase, **ajustes):
    cfg = copy.deepcopy(config.DEFECTOS)
    cfg["efectos"] = ajustes
    return Contexto(cfg, TEMA, fase)


class PruebasEfectos(unittest.TestCase):
    def setUp(self):
        self.registro = efectos.cargar()

    def test_hay_efectos_animados_y_estaticos(self):
        animados = {n for n, e in self.registro.items() if e.animado}
        self.assertTrue({"arcoiris", "respiracion", "onda", "tema_ciclo"} <= animados)
        self.assertTrue({"tema", "fijo", "degradado", "apagado"} <= set(self.registro) - animados)

    def test_todos_devuelven_8_colores_validos_en_cualquier_fase(self):
        for nombre, e in self.registro.items():
            for fase in [0, 0.013, 0.5, 1, 3.7, 12.34, 99.9, 1234.5]:
                salida = e.render(contexto(fase))
                self.assertEqual(len(salida), 8, nombre)
                for rgb in salida:
                    self.assertEqual(len(rgb), 3, nombre)
                    self.assertTrue(all(0 <= v <= 255 for v in rgb), f"{nombre} fase {fase}: {rgb}")

    def test_los_efectos_animados_cambian_con_la_fase_y_los_estaticos_no(self):
        for nombre, e in self.registro.items():
            a, b = e.render(contexto(0.0)), e.render(contexto(1.1))
            if e.animado and nombre != "respiracion":
                self.assertNotEqual(a, b, nombre)
            if not e.animado:
                self.assertEqual(a, b, nombre)

    def test_la_onda_avanza_de_izquierda_a_derecha(self):
        def cresta(fase):
            salida = efectos.REGISTRO["onda"].render(contexto(fase))
            return max(range(8), key=lambda i: sum(salida[i]))

        posiciones = [cresta(f / 10) for f in range(0, 20)]
        self.assertEqual(posiciones, sorted(posiciones))
        self.assertGreater(posiciones[-1], posiciones[0])

    def test_la_respiracion_sube_y_baja_sin_salirse_de_rango(self):
        niveles = [sum(efectos.REGISTRO["respiracion"].render(contexto(f / 20))[0]) for f in range(0, 81)]
        self.assertEqual(min(niveles), 0)
        self.assertGreater(max(niveles), 100)

    def test_el_arcoiris_recorre_tonos_distintos_en_las_columnas(self):
        salida = efectos.REGISTRO["arcoiris"].render(contexto(0))
        self.assertEqual(len(set(salida)), 8)

    def test_color_de_efecto_personalizado_y_del_tema(self):
        self.assertEqual(contexto(0).color_efecto("onda"), colores.acento_tema(TEMA, config.DEFECTOS["tema"]))
        self.assertEqual(contexto(0, onda={"color": "#00ff00"}).color_efecto("onda"), (0, 255, 0))
        self.assertEqual(contexto(0, onda={"color": "basura"}).color_efecto("onda"), colores.acento_tema(TEMA, config.DEFECTOS["tema"]))


if __name__ == "__main__":
    unittest.main()
