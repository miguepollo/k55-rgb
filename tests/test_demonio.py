import os
import unittest

from entorno import Entorno
from k55 import colores, config, daemon, efectos, rutas


class TecladoFalso:
    def __init__(self):
        self.conectado = False
        self.nodo = None
        self.listo = False
        self.ultimo_estado = 0
        self.presente = True
        self.permisos_pendientes = 0
        self.aceptar_fotogramas = True
        self.eventos = []

    def conectar(self):
        if self.permisos_pendientes > 0:
            self.permisos_pendientes -= 1
            raise PermissionError(13, "Permission denied", "/dev/hidraw9")
        if not self.presente:
            return False
        self.conectado, self.nodo, self.listo = True, "/dev/hidraw9", False
        self.eventos.append("conectar")
        return True

    def cerrar(self):
        if self.conectado:
            self.eventos.append("cerrar")
        self.conectado, self.nodo, self.listo = False, None, False

    def iniciar_software(self):
        self.listo = True
        self.eventos.append("software")
        return True

    def modo_hardware(self):
        self.listo = False
        self.eventos.append("hardware")
        return True

    def enviar(self, cols):
        if not self.aceptar_fotogramas:
            self.ultimo_estado = 3
            return False
        self.eventos.append(("fotograma", tuple(cols)))
        return True

    def fotogramas(self):
        return [e[1] for e in self.eventos if isinstance(e, tuple)]


class Reloj:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def avanzar(self, s):
        self.t += s


class PruebasDemonio(Entorno):
    def setUp(self):
        super().setUp()
        self.tk = TecladoFalso()
        self.reloj = Reloj()
        self.suspension = [0.0]
        self.d = daemon.Demonio(self.tk, self.reloj, lambda: self.suspension[0])

    def paso(self, avanza=0.0):
        self.reloj.avanzar(avanza)
        self.d.paso()

    def test_arranque_conecta_inicia_software_y_envia_un_fotograma(self):
        self.paso()
        self.assertEqual(self.tk.eventos[:2], ["conectar", "software"])
        self.assertEqual(len(self.tk.fotogramas()), 1)
        esperado = colores.degradado_tema(colores.cargar_tema(), config.DEFECTOS["tema"])
        self.assertEqual(list(self.tk.fotogramas()[0]), esperado)

    def test_no_reenvia_hasta_el_refresco(self):
        self.paso()
        self.paso(1.0)
        self.paso(5.0)
        self.assertEqual(len(self.tk.fotogramas()), 1)
        self.paso(daemon.REFRESCO)
        self.assertEqual(len(self.tk.fotogramas()), 2)

    def test_cambio_de_brillo_se_aplica_en_un_paso(self):
        self.paso()
        config.actualizar(lambda c: c["general"].update(brillo=50))
        self.paso(0.25)
        ultimo = self.tk.fotogramas()[-1]
        base = colores.degradado_tema(colores.cargar_tema(), config.DEFECTOS["tema"])
        self.assertEqual(list(ultimo), colores.escalar(base, 50))

    def test_cambio_de_tema_se_aplica_en_un_paso(self):
        self.paso()
        self.escribir_tema('accent = "#00ff00"\ncolor5 = "#00ff00"\n')
        self.paso(0.25)
        self.assertEqual(self.tk.fotogramas()[-1][0][1] > self.tk.fotogramas()[-1][0][0], True)

    def test_sin_fichero_de_tema_se_usa_la_paleta_de_respaldo(self):
        os.remove(rutas.TEMA)
        self.d = daemon.Demonio(self.tk, self.reloj, lambda: 0.0)
        self.paso()
        enviado = list(self.tk.fotogramas()[-1])
        self.assertEqual(enviado, colores.degradado_tema({}, config.DEFECTOS["tema"]))
        self.assertNotEqual(enviado[0], enviado[-1])
        self.assertEqual(sum(1 for c in enviado if c == (255, 204, 204)), 0)
        self.paso(5.0)
        self.assertEqual(len(self.tk.fotogramas()), 1)

    def test_modo_apagado_y_fijo(self):
        self.paso()
        config.actualizar(lambda c: c["general"].update(modo="apagado"))
        self.paso(0.25)
        self.assertEqual(set(self.tk.fotogramas()[-1]), {(0, 0, 0)})
        config.actualizar(lambda c: (c["general"].update(modo="fijo"), c["fijo"].update(color="#102030")))
        self.paso(0.25)
        self.assertEqual(set(self.tk.fotogramas()[-1]), {(0x10, 0x20, 0x30)})

    def test_hardware_y_vuelta_a_software(self):
        self.paso()
        config.actualizar(lambda c: c["general"].update(hardware=True))
        self.paso(0.25)
        self.assertEqual(self.tk.eventos[-1], "hardware")
        n = len(self.tk.eventos)
        self.paso(30)
        self.assertEqual(len(self.tk.eventos), n)
        config.actualizar(lambda c: c["general"].update(hardware=False))
        self.paso(0.25)
        self.assertEqual(self.tk.eventos[-2], "software")
        self.assertIsInstance(self.tk.eventos[-1], tuple)

    def test_fotograma_rechazado_reinicializa(self):
        self.paso()
        self.tk.aceptar_fotogramas = False
        config.actualizar(lambda c: c["general"].update(brillo=20))
        self.paso(0.25)
        self.assertFalse(self.tk.listo)
        self.tk.aceptar_fotogramas = True
        self.paso(0.6)
        self.assertEqual(self.tk.eventos.count("software"), 2)
        self.assertIsInstance(self.tk.eventos[-1], tuple)

    def test_reanudacion_tras_suspender_reabre_el_teclado(self):
        self.paso()
        self.suspension[0] += 600
        self.paso(0.25)
        self.assertIn("cerrar", self.tk.eventos)
        self.paso(1.1)
        self.assertEqual(self.tk.eventos.count("conectar"), 2)
        self.assertEqual(self.tk.eventos.count("software"), 2)

    def test_desenchufar_y_enchufar(self):
        self.paso()
        self.tk.presente = False
        self.tk.conectado = False
        self.paso(2)
        self.paso(2)
        self.tk.presente = True
        self.paso(2)
        self.assertEqual(self.tk.eventos.count("conectar"), 2)

    def test_permiso_tardio_de_udev_se_reintenta_enseguida(self):
        self.tk.permisos_pendientes = 3
        for _ in range(3):
            self.paso(0.5)
        self.assertEqual(self.tk.eventos, [])
        self.paso(0.5)
        self.assertEqual(self.tk.eventos[:2], ["conectar", "software"])
        self.assertEqual(len(self.tk.fotogramas()), 1)

    def test_modo_desconocido_cae_en_tema(self):
        config.actualizar(lambda c: c["general"].update(modo="inexistente"))
        self.paso(0.25)
        self.assertEqual(self.d.efecto_actual().nombre, "tema")
        self.assertEqual(len(self.tk.fotogramas()), 1)

    def test_efecto_animado_respeta_los_fps_y_la_velocidad(self):
        def prueba(ctx):
            return [(int(ctx.fase * 10) % 256, 0, 0)] * ctx.columnas

        efectos.cargar()
        efectos.efecto("_prueba", "Prueba", animado=True)(prueba)
        self.addCleanup(efectos.REGISTRO.pop, "_prueba", None)
        config.actualizar(lambda c: c["general"].update(modo="_prueba", velocidad=50))
        self.paso()
        n0 = len(self.tk.fotogramas())
        for _ in range(10):
            self.paso(1.0 / self.d.fps())
        self.assertEqual(len(self.tk.fotogramas()) - n0, 10)
        a = self.tk.fotogramas()[-1][0][0]
        config.actualizar(lambda c: c["general"].update(velocidad=100))
        self.paso(1.0 / self.d.fps())
        for _ in range(10):
            self.paso(1.0 / self.d.fps())
        b = self.tk.fotogramas()[-1][0][0]
        self.assertGreater(b - a, 10)

    def test_efecto_que_falla_no_tumba_el_demonio(self):
        def roto(ctx):
            raise RuntimeError("fallo de prueba")

        efectos.cargar()
        efectos.efecto("_roto", "Roto")(roto)
        self.addCleanup(efectos.REGISTRO.pop, "_roto", None)
        config.actualizar(lambda c: c["general"].update(modo="_roto"))
        self.paso(0.25)
        self.assertEqual(len(self.tk.fotogramas()), 1)

    def test_config_ilegible_conserva_la_anterior(self):
        self.paso()
        with open(config.rutas.CONFIG, "w") as f:
            f.write("esto no es [toml")
        self.paso(0.25)
        self.assertEqual(self.d.cfg["general"]["modo"], "tema")

    def test_cierre_envia_modo_hardware_y_publica_inactivo(self):
        import json
        from k55 import rutas
        self.paso()
        self.d.cerrar()
        self.assertEqual(self.tk.eventos[-2:], ["hardware", "cerrar"])
        with open(rutas.ESTADO) as f:
            self.assertIs(json.load(f)["activo"], False)

    def test_publica_estado_con_los_campos_que_lee_el_widget(self):
        import json
        from k55 import rutas
        self.paso()
        with open(rutas.ESTADO) as f:
            est = json.load(f)
        for campo in ("activo", "conectado", "modo", "etiqueta", "brillo", "hardware", "colores", "actualizado"):
            self.assertIn(campo, est)
        self.assertEqual(len(est["colores"]), 8)


if __name__ == "__main__":
    unittest.main()
