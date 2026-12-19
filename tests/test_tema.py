import contextlib
import io
import unittest

from entorno import Entorno
from k55 import acciones, cli, colores, config, daemon
from test_demonio import Reloj, TecladoFalso


def ejecutar_cli(*argv):
    salida, error = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
        try:
            codigo = cli.main(list(argv))
        except SystemExit as e:
            codigo = e.code
    return codigo, salida.getvalue(), error.getvalue()


class PruebasAjustesTema(Entorno):
    def test_valores_validos_se_guardan_en_forma_canonica(self):
        acciones.poner_tema("sat", "2")
        acciones.poner_tema("piso", "0,35")
        acciones.poner_tema("acento", "color4")
        acciones.poner_tema("segundo", "blue")
        t = config.cargar()["tema"]
        self.assertEqual((t["sat"], t["piso"], t["acento"], t["segundo"]), (2.0, 0.35, "color4", ["blue"]))
        with open(config.rutas.CONFIG) as f:
            texto = f.read()
        self.assertIn("sat = 2.0", texto)
        self.assertIn("piso = 0.35", texto)

    def test_auto_devuelve_los_valores_por_defecto(self):
        acciones.poner_tema("acento", "color4")
        acciones.poner_tema("segundo", "blue")
        acciones.poner_tema("acento", "auto")
        acciones.poner_tema("segundo", "auto")
        t = config.cargar()["tema"]
        self.assertEqual(t["acento"], config.DEFECTOS["tema"]["acento"])
        self.assertEqual(t["segundo"], config.DEFECTOS["tema"]["segundo"])

    def test_invertir_acepta_alternar_y_booleanos(self):
        self.assertTrue(acciones.poner_tema("invertir", "alternar")["invertir"])
        self.assertFalse(acciones.poner_tema("invertir", "alternar")["invertir"])
        for texto, esperado in (("sí", True), ("on", True), ("no", False), ("0", False)):
            self.assertEqual(acciones.poner_tema("invertir", texto)["invertir"], esperado)

    def test_valores_invalidos_se_rechazan_sin_tocar_el_fichero(self):
        acciones.poner_tema("sat", "2")
        with open(config.rutas.CONFIG) as f:
            antes = f.read()
        for campo, valor in (
            ("sat", "9"), ("sat", "-1"), ("sat", "mucho"), ("piso", "1.5"), ("invertir", "quizá"),
            ("acento", "mal nombre"), ("acento", "a;b"), ("segundo", ""), ("sat", None), ("bicho", "1"),
        ):
            with self.assertRaises(ValueError, msg=f"{campo}={valor!r}"):
                acciones.poner_tema(campo, valor)
        with open(config.rutas.CONFIG) as f:
            self.assertEqual(f.read(), antes)

    def test_restaurar_solo_toca_la_seccion_del_tema(self):
        acciones.poner_tema("sat", "3")
        config.actualizar(lambda c: c["general"].update(brillo=40))
        acciones.poner_tema("restaurar")
        cfg = config.cargar()
        self.assertEqual(cfg["tema"], config.DEFECTOS["tema"])
        self.assertEqual(cfg["general"]["brillo"], 40)


class PruebasComandoTema(Entorno):
    def test_sin_argumentos_lista_los_ajustes_y_el_degradado(self):
        codigo, salida, _ = ejecutar_cli("tema")
        self.assertEqual(codigo, 0)
        for palabra in ("acento", "segundo", "sat", "piso", "invertir", "degradado #"):
            self.assertIn(palabra, salida)
        self.assertEqual(len(salida.splitlines()[-1].split()), 9)

    def test_cambiar_un_ajuste_lo_confirma(self):
        codigo, salida, _ = ejecutar_cli("tema", "sat", "2")
        self.assertEqual((codigo, salida.strip()), (0, "tema.sat = 2.0"))

    def test_error_de_validacion_sale_con_1_y_mensaje_en_espanol(self):
        codigo, _, error = ejecutar_cli("tema", "sat", "9")
        self.assertEqual(codigo, 1)
        self.assertIn("entre 0 y 4", error)

    def test_avisa_si_el_color_no_existe_en_el_tema_actual(self):
        codigo, salida, error = ejecutar_cli("tema", "segundo", "inventado")
        self.assertEqual(codigo, 0)
        self.assertIn("inventado", error)
        self.assertIn("aviso", error)
        _, _, error = ejecutar_cli("tema", "segundo", "color5")
        self.assertEqual(error, "")

    def test_el_degradado_mostrado_cambia_con_los_ajustes(self):
        _, antes, _ = ejecutar_cli("tema")
        ejecutar_cli("tema", "invertir", "sí")
        _, despues, _ = ejecutar_cli("tema")
        a = antes.splitlines()[-1].split()[1:]
        b = despues.splitlines()[-1].split()[1:]
        self.assertEqual(a, b[::-1])


class PruebasDemonioConTema(Entorno):
    def setUp(self):
        super().setUp()
        self.tk, self.reloj = TecladoFalso(), Reloj()
        self.d = daemon.Demonio(self.tk, self.reloj, lambda: 0.0)

    def paso(self, avanza=0.25):
        self.reloj.avanzar(avanza)
        self.d.paso()

    def test_cada_ajuste_del_tema_se_refleja_en_el_siguiente_fotograma(self):
        self.paso(0)
        base = list(self.tk.fotogramas()[-1])
        self.assertEqual(base, colores.degradado_tema(colores.cargar_tema(), config.DEFECTOS["tema"]))
        vistos = [base]
        for campo, valor in (("invertir", "sí"), ("sat", "0"), ("piso", "0"), ("acento", "color5")):
            acciones.poner_tema(campo, valor)
            self.paso()
            esperado = colores.degradado_tema(colores.cargar_tema(), config.cargar()["tema"])
            self.assertEqual(list(self.tk.fotogramas()[-1]), esperado, campo)
            vistos.append(esperado)
        self.assertEqual(len({tuple(v) for v in vistos}), len(vistos))

    def test_invertir_da_el_degradado_al_reves(self):
        self.paso(0)
        normal = list(self.tk.fotogramas()[-1])
        acciones.poner_tema("invertir", "sí")
        self.paso()
        self.assertEqual(list(self.tk.fotogramas()[-1]), normal[::-1])

    def test_los_efectos_con_acento_siguen_el_ajuste(self):
        config.actualizar(lambda c: c["general"].update(modo="onda"))
        self.paso(0)
        antes = list(self.tk.fotogramas()[-1])
        acciones.poner_tema("acento", "color5")
        self.paso()
        self.assertNotEqual(list(self.tk.fotogramas()[-1]), antes)


if __name__ == "__main__":
    unittest.main()
