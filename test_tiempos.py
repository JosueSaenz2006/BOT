"""Pruebas de temporización y entrada. No se usa el portapapeles del escritorio."""
import json
import unittest
from contextlib import nullcontext
from unittest.mock import MagicMock, call, patch

import app
import asistente
import motor
import portapapeles as clip
import rutinas as r
import windows as win


class Tiempos(unittest.TestCase):
    def setUp(self):
        self.s = motor.Sesion(MagicMock())
        self.s.dormir = MagicMock()
        self.s.ventana = MagicMock()
        self.s.ventana.capturar.return_value = (None, (10, 20, 300, 300))
        self.s.ejecutar = MagicMock(return_value=(None, (30, 20), False))
        self.enterContext(patch.object(win, "cursor", return_value=(1, 1)))
        self.enviar = self.enterContext(patch.object(win, "enviar"))
        self.azar = self.enterContext(patch.object(motor, "uniform", return_value=1.1))

    @staticmethod
    def accion(**opciones):
        return r.Paso("Botón", tipo="punto", posicion=(30, 20), **opciones)

    def test_dos_intervalos_para_tres_acciones(self):
        self.azar.side_effect = [1.0, 2.5]
        self.s.reproducir(r.Rutina("Tres", [self.accion() for _ in range(3)]))
        self.assertEqual(self.azar.call_args_list, [call(1., 2.5)]*2)
        self.assertEqual(self.s.dormir.call_args_list, [call(1.), call(2.5)])
        self.assertEqual(self.s.ejecutar.call_count, 3)

    def test_esperas_explicitas_no_se_suman(self):
        self.s.confirmar = MagicMock()
        pasos = [self.accion(), r.Paso("Cargar", tipo="espera", espera=4),
                 self.accion(), r.Paso("Verificar", tipo="pausa"), self.accion(),
                 self.accion(espera_aleatoria=False, espera=.4)]
        self.s.reproducir(r.Rutina("Mixta", pasos))
        self.azar.assert_not_called()
        self.assertEqual(self.s.dormir.call_args_list, [call(4), call(.4)])
        self.s.confirmar.assert_called_once()

    def test_reanudar_sin_espera_inicial(self):
        self.s.reproducir(r.Rutina("Reanudar", [self.accion(), self.accion()]), desde=1)
        self.s.dormir.assert_not_called()

    def test_colab_entre_acciones(self):
        self.s.consultar = MagicMock(return_value=asistente.Propuesta("clic", (30, 20), "Siguiente"))
        self.s.guiar("Consulta", "simulado", 2)
        self.azar.assert_called_once_with(1., 2.5)
        self.assertEqual(self.s.dormir.call_args_list, [call(.65), call(1.1)])

    def test_teclear_espacios_y_unicode(self):
        self.azar.side_effect = [.75, 1.25]
        self.s.introducir("A ñ", "teclear", (), (), "Texto")
        self.assertEqual(self.azar.call_args_list, [call(.75, 1.25)]*2)
        self.assertEqual(self.s.dormir.call_args_list, [call(.75), call(1.25)])
        letras = [chr(c.args[0][0].entrada.tecla.scan) for c in self.enviar.call_args_list]
        self.assertEqual("".join(letras), "A ñ")

    def test_ctrl_v_y_orden_de_teclas(self):
        with patch.object(clip, "temporal", return_value=nullcontext(True)) as cp:
            self.s.introducir("0123456789012", "pegar", (), (), "RUC")
        cp.assert_called_once_with("0123456789012")
        self.azar.assert_not_called()
        self.enviar.assert_called_once()
        teclas = [e.entrada.tecla for e in self.enviar.call_args.args[0]]
        self.assertEqual([(t.vk, t.flags) for t in teclas], [(17, 0), (86, 0), (86, 2), (17, 2)])

    def test_teclear_si_no_se_puede_pegar(self):
        with patch.object(clip, "temporal", return_value=nullcontext(False)):
            self.s.introducir("0123456789012", "pegar", (), (), "RUC")
        self.assertEqual(self.enviar.call_count, 13)
        self.assertEqual(self.azar.call_args_list, [call(.75, 1.25)]*12)

    def test_cancelar_entre_caracteres(self):
        self.s.dormir.side_effect = lambda _:self.s.teclas.fin.set()
        with self.assertRaises(motor.Detenido):
            self.s.introducir("123", "teclear", (), (), "Texto")
        self.enviar.assert_called_once()

    def test_perdida_de_foco_evitar_siguiente_letra(self):
        self.s.ventana.verificar.side_effect = [None, None, RuntimeError("Cambio de foco")]
        with self.assertRaisesRegex(RuntimeError, "Cambio de foco"):
            self.s.introducir("123", "teclear", (), (), "Texto")
        self.enviar.assert_called_once()

    def test_valores_anteriores_y_validacion(self):
        obj = json.loads(r.Rutina("Ejemplo", [self.accion()]).texto())
        obj["pasos"][0].pop("espera_aleatoria")
        paso = r.desde_texto(json.dumps(obj)).pasos[0]
        self.assertTrue(paso.espera_aleatoria)
        self.assertEqual(paso.escritura, "pegar")
        for campo, valor in (("espera_aleatoria", "false"), ("escritura", "otro")):
            with self.assertRaises(ValueError):
                self.accion(**{campo:valor}).validar()


class Portapapeles(unittest.TestCase):
    """Sustituye las llamadas de escritorio. Conserva la gestión real de bloques de memoria."""
    def setUp(self):
        self.u = self.enterContext(patch.object(clip, "u"))
        self.u.CreateWindowExW.return_value = 12
        self.u.GetClipboardOwner.return_value = 12
        self.u.GetClipboardSequenceNumber.return_value = 11
        self.u.OpenClipboard.return_value = True
        self.datos = {}
        self.u.EmptyClipboard.side_effect = self.vaciar
        self.u.SetClipboardData.side_effect = self.asignar
        self.u.GetClipboardData.side_effect = self.datos.get
        self.u.EnumClipboardFormats.side_effect = lambda actual: next(
            (k for k in sorted(self.datos) if k > actual), 0)
        self.addCleanup(self.vaciar)

    def asignar(self, formato, bloque):
        self.datos[formato] = bloque
        return bloque

    def vaciar(self):
        for h in self.datos.values():
            clip.k.GlobalFree(h)
        self.datos.clear()
        return True

    def test_restaurar_aun_si_se_cancela(self):
        anterior = "Texto original\0".encode("utf-16-le")
        clip._poner(anterior)
        with self.assertRaises(motor.Detenido):
            with clip.temporal("Prueba") as ok:
                self.assertTrue(ok)
                self.assertIn(clip.EXCLUIR, self.datos)
                self.assertTrue(clip._respaldo().startswith("Prueba\0".encode("utf-16-le")))
                raise motor.Detenido
        self.assertTrue(clip._respaldo().startswith(anterior))

    def test_si_estaba_vacio_queda_vacio(self):
        with clip.temporal("Texto") as ok:
            self.assertTrue(ok)
        self.assertFalse(self.datos)

    def test_no_sobrescribir_nueva_copia(self):
        nuevo = "Otro valor\0".encode("utf-16-le")
        with clip.temporal("Texto") as ok:
            self.assertTrue(ok)
            self.u.GetClipboardSequenceNumber.return_value = 12
            clip._poner(nuevo)
        self.assertTrue(clip._respaldo().startswith(nuevo))

    def test_no_tocar_imagenes(self):
        self.u.EnumClipboardFormats.return_value = 2
        self.u.EnumClipboardFormats.side_effect = None
        with clip.temporal("Texto") as ok:
            self.assertFalse(ok)
        self.u.EmptyClipboard.assert_not_called()
        self.u.GetClipboardData.assert_not_called()
