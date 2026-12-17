"""Pruebas sin usar el cursor del escritorio, conexiones remotas ni datos del usuario."""
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch, MagicMock

import app
import asistente as ia
import motor
import rutinas as r
import vision
import windows as win
import cv2 as cv
import numpy as np


def pantalla(nombre):
    # Recrear la posición de los controles sin el documento ni los datos del portal.
    if nombre == "visor":
        fondo = np.full((847, 1917, 3), 56, np.uint8)
        fondo[87:127, 1710:1793] = pantalla("impresora")
        return fondo
    if nombre == "sugerencia":
        fondo = np.full((235, 845, 3), 255, np.uint8)
        fondo[52:92, 146:242] = pantalla("ruc_activo")
        return fondo
    return cv.imdecode(np.frombuffer((r.RECURSOS/(nombre+".png")).read_bytes(), np.uint8), cv.IMREAD_COLOR)


class Vision(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        vision.iniciar_opencl()

    def test_portal(self):
        for p, archivo in zip(r.consulta().pasos, [
                "ruc", "campo_ruc", None, "consultar", "certificado", "continuar", "visor", None, "guardar", None]):
            p.validar()
            if archivo:
                with self.subTest(control=archivo):
                    m = vision.localizar(pantalla(archivo), p.imagen, p.punto)
                    self.assertGreater(m.valor, .98)
                    if archivo == "visor":
                        self.assertEqual(m.punto, (1773, 107))

    def test_radio(self):
        p = r.consulta().pasos[0]
        for archivo, esperado in (("ruc", False), ("ruc_activo", True), ("sugerencia", True)):
            fondo = pantalla(archivo)
            m = vision.localizar(fondo, p.imagen, p.punto)
            self.assertEqual(vision.radio_marcado(fondo, m), esperado)

    def test_escalas_y_desplazamiento(self):
        p = r.practica().pasos[0]
        for e in (.8, 1., 1.25, 1.5):
            base = np.full((320, 680, 3), 240, np.uint8)
            ref = cv.resize(p.imagen, None, fx=e, fy=e)
            h, w = ref.shape[:2]
            base[85:85+h, 264:264+w] = ref
            m = vision.localizar(base, p.imagen, p.punto)
            self.assertIsNotNone(m, e)
            self.assertLessEqual(abs(m.punto[0] - (264+round(p.punto[0]*e))), 2)

    def test_duplicado_y_ausente(self):
        p = r.practica().pasos[0]
        base = np.full((250, 650, 3), 255, np.uint8)
        self.assertIsNone(vision.localizar(base, p.imagen, p.punto))
        for x in (15, 350):
            base[30:67, x:x+115] = p.imagen
        with self.assertRaises(vision.Ambiguo):
            vision.localizar(base, p.imagen, p.punto)

    def test_bordes_de_ventana(self):
        img = pantalla("consultar")
        for pt in ((0, 0), (152, 69)):
            tile, offset = vision.recorte(img, *pt)
            self.assertEqual(vision.localizar(img, tile, offset).punto, pt)

    def test_cambio(self):
        frame = pantalla("consultar")
        self.assertFalse(vision.misma_zona(frame, np.zeros_like(frame), (74, 35)))
        self.assertTrue(vision.misma_zona(frame, frame.copy(), (74, 35)))


class Colab(unittest.TestCase):
    def test_solo_loopback(self):
        for url in ("https://api.openai.com/v1", "http://127.0.0.1:8181@ejemplo.net/v1",
                    "http://0.0.0.0:8181/v1", "http://127.0.0.1:99999/v1", "http://localhost:12/v1"):
            with patch.object(ia, "BASE_URL", url), self.assertRaises(ValueError):
                ia.puerto()

    def test_sse(self):
        obj = {"accion":"clic", "motivo":"Consultar", "x":500, "y":500}
        def evento(c, fin=None):
            return b"data: "+json.dumps({"choices":[{"delta":c, "finish_reason":fin}]}).encode()+b"\n"
        data = [evento({"reasoning_content":"descartado"}), evento({"content":json.dumps(obj)}),
                evento({}, "stop"), b"data: [DONE]\n"]
        texto = ia.stream(data, lambda: None)
        self.assertEqual(ia.interpretar(texto, 101, 91).punto, (50, 45))
        self.assertNotIn("descartado", texto)
        with self.assertRaises(RuntimeError):
            ia.stream(data[:2], lambda: None)

    def test_limites(self):
        obj = {"accion":"clic", "motivo":"Continuar", "x":500, "y":500}
        for cambio in ({"x":-1}, {"y":1001}, {"x":True}, {"accion":"teclear"}, {"orden":"abrir"}):
            with self.assertRaises(ValueError):
                ia.interpretar(json.dumps(obj | cambio), 1920, 1080)
        with self.assertRaises(ValueError):
            ia.interpretar("", 1024, 768)

    def test_solicitud(self):
        data = ia.solicitud(pantalla("continuar"), "Continuar", "ejemplo", [])
        self.assertTrue(data["stream"])
        self.assertEqual(data["thinking_budget_tokens"], 0)
        self.assertFalse(data["chat_template_kwargs"]["preserve_thinking"])
        self.assertFalse(data["chat_template_kwargs"]["enable_thinking"])
        self.assertTrue(data["messages"][1]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,"))

    def test_no_enviar_si_cambia_el_modelo(self):
        with patch.object(ia, "_estado", return_value=ia.Servidor("otro", 100, True)), \
                patch.object(ia, "conexion") as conn, self.assertRaises(RuntimeError):
            ia.proponer(pantalla("continuar"), "x", "uno", [], lambda:None, threading.Event())
        conn.assert_not_called()


class Motor(unittest.TestCase):
    def test_guardar_en_pausa(self):
        ses = motor.Sesion(lambda *_:None)
        ses.teclas.guardar.set()
        self.assertTrue(ses.pausar_grabacion())
        self.assertFalse(ses.teclas.grabando)

    def test_cancelar_mientras_espera_ia(self):
        ses = motor.Sesion(lambda *_:None)
        ses.ventana = MagicMock(hwnd=5)
        def esperando(*args):
            ses.teclas.fin.wait(2)
        with patch.object(ia, "proponer", esperando), patch.object(win, "activa", return_value=10):
            with self.assertRaises(motor.Detenido):
                ses.consultar("Colab")
        self.assertTrue(ses.teclas.fin.is_set())

    def test_no_hacer_clic_si_ia_pide_intervencion(self):
        ses = motor.Sesion(lambda *_:None)
        ses.ventana = MagicMock(hwnd=5)
        ses.ventana.capturar.return_value = (pantalla("consultar"), (0,0,153,70))
        propuesta = ia.Propuesta("manual", (0,0), "Comprueba el resultado.")
        with patch.object(ses, "consultar", return_value=propuesta), patch.object(win, "clic") as click:
            self.assertIn("Tu turno", ses.guiar("objetivo", "test", 1))
            click.assert_not_called()

    def test_grabar_antes_del_clic(self):
        ses = motor.Sesion(lambda *_:None)
        ses.ventana = MagicMock(hwnd=5)
        ses.ventana.capturar.return_value = (pantalla("consultar"), (100, 80, 153, 70))
        def clic(titulo, *args):
            if titulo.startswith("Grabando · 0"):
                ses.teclas.clics.put((time.monotonic(), 174, 115, 5, 5))
                ses.teclas.guardar.set()
        ses.avisar = clic
        with tempfile.TemporaryDirectory(dir=r.BASE) as tmp, patch.object(r, "DATOS", Path(tmp)), \
                patch.object(win, "activa", return_value=5):
            res = ses.grabar()
            leida = r.cargar(res.archivo)
            self.assertEqual(len(leida.pasos), 1)
            p = leida.pasos[0]
            self.assertEqual(vision.localizar(pantalla("consultar"), p.imagen, p.punto).punto, (74, 35))

    def test_rechazar_pantalla_distinta(self):
        ses = motor.Sesion(lambda *_:None)
        ses.ventana = MagicMock()
        ses.ventana.capturar.return_value = (pantalla("guardar"), (0, 0, 153, 70))
        with patch.object(win, "clic") as click, patch.object(win, "mover") as mover, self.assertRaises(RuntimeError):
            ses.ejecutar(pantalla("consultar"), (0, 0, 153, 70), (74, 35), "clic", False)
        click.assert_not_called()
        mover.assert_not_called()

    def test_cancelar(self):
        ses = motor.Sesion(lambda *_:None)
        ses.teclas.fin.set()
        with self.assertRaises(motor.Detenido):
            ses.reproducir(r.practica())

    def test_movimiento_humano(self):
        ses = motor.Sesion(lambda *_:None)
        ses.puntero = (10, 12)
        with patch.object(win, "cursor", return_value=(50,50)), self.assertRaises(motor.Detenido):
            ses.revisar()

    def test_foco(self):
        with patch.object(win, "activa", return_value=333), patch.object(win, "proceso", return_value=12):
            with self.assertRaises(RuntimeError):
                win.Ventana(555)

    def test_ruc(self):
        with patch.object(win, "enviar") as enviar:
            win.escribir_ruc("0123456789012")
            self.assertEqual(len(enviar.call_args.args[0]), 26)
            with self.assertRaises(ValueError):
                win.escribir_ruc("012345678901X")


if __name__ == "__main__":
    unittest.main()
