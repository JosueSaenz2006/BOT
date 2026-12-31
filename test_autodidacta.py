"""Pruebas del radar OpenCV, descubrimiento autodidacta y cambio de modelo (solo datos sintéticos)."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import cv2 as cv
import numpy as np

import agente
import asistente
import autodidacta
import motor
import rutinas as r
import skills as sk
import vision


def _boton_sintetico(texto, color_fondo=(195, 110, 40), ancho=120, alto=42):
    img = np.full((alto, ancho, 3), color_fondo, dtype=np.uint8)
    cv.rectangle(img, (1, 1), (ancho - 2, alto - 2), (240, 240, 240), 2)
    cv.putText(img, texto, (12, alto // 2 + 6), cv.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv.LINE_AA)
    return img


def _json_auto(**campos):
    base = {
        "accion": "clic", "control_opencv": "", "x": 0, "y": 0, "x2": 0, "y2": 0,
        "texto": "", "tecla": "", "delta": 0, "segundos": 0.0,
        "skill": "", "parametros": "", "motivo": "Acción autodidacta",
    }
    base.update(campos)
    return json.dumps(base, ensure_ascii=False)


class RadarOpenCV(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        vision.iniciar_opencl()

    def test_escanear_candidatos_multiples_y_punto_calibrado(self):
        b1 = _boton_sintetico("UNO", (190, 90, 30))
        b2 = _boton_sintetico("DOS", (40, 150, 70))
        escena = np.full((320, 640, 3), 240, dtype=np.uint8)
        escena[50:92, 60:180] = b1
        escena[180:222, 420:540] = b2
        entradas = [
            ("F1", "Boton uno", "Flujo [1/2]", "clic", "Boton dos (clic)", b1, (35, 21)),
            ("F2", "Boton dos", "Flujo [2/2]", "clic", "fin", b2, (90, 21)),
        ]
        det = vision.escanear_candidatos(escena, entradas)
        self.assertEqual(len(det), 2)
        self.assertEqual({d.id_control for d in det}, {"C1", "C2"})
        por_id = {d.id_plantilla: d for d in det}
        self.assertGreater(por_id["F1"].valor, 0.90)
        self.assertGreater(por_id["F2"].valor, 0.90)
        self.assertEqual(por_id["F1"].punto, (95, 71))
        self.assertEqual(por_id["F2"].punto, (510, 201))

    def test_analizar_punto_opencv_sobel_snap_y_estable(self):
        escena = np.full((240, 320, 3), 245, dtype=np.uint8)
        cv.rectangle(escena, (100, 100), (160, 140), (30, 80, 200), -1)
        # Punto en fondo plano a 10 px del borde izquierdo del botón -> debe ajustarse hacia x >= 100.
        info_plano = vision.analizar_punto_opencv(escena, (90, 120))
        self.assertTrue(info_plano["ajustado"])
        self.assertGreater(info_plano["punto"][0], 90)
        # Punto dentro de zona con texto/bordes -> no debe moverse.
        b = _boton_sintetico("TEXTO", (180, 80, 30))
        escena[20:62, 20:140] = b
        info_btn = vision.analizar_punto_opencv(escena, (70, 41))
        self.assertFalse(info_btn["ajustado"])
        self.assertEqual(info_btn["punto"], (70, 41))


class AutodidactaYModelos(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=r.BASE)
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        vacia = self.tmp / "plantillas_vacia"
        vacia.mkdir()
        self.enterContext(patch.object(r, "RECURSOS", vacia))
        self.enterContext(patch.object(r, "DATOS", self.tmp / "datos"))
        self.enterContext(patch.object(sk, "SKILLS_DIR", self.tmp / "skills"))
        self.enterContext(patch.object(sk, "PROGRESO_ARCHIVO", self.tmp / "datos" / "progreso.json"))

    def test_catalogo_mosaico_anotar_e_inventario(self):
        b1 = _boton_sintetico("ABRIR", (180, 100, 30))
        b2 = _boton_sintetico("OK", (50, 160, 80))
        rut = r.Rutina("Flujo sintético", [
            r.Paso("Abrir panel", b1, (45, 20), tipo="clic"),
            r.Paso("Aceptar", b2, (60, 21), tipo="clic"),
        ], objetivo="Abrir y aceptar")

        cat = autodidacta.construir_catalogo_visual([rut])
        self.assertEqual([c["id"] for c in cat], ["F1", "F2"])
        inv = autodidacta.inventario_flujos([rut], cat)
        self.assertEqual(inv[0]["pasos"][0]["id_imagen"], "F1")
        self.assertEqual(inv[0]["pasos"][1]["id_imagen"], "F2")

        mos = autodidacta.mosaico_flujos(cat)
        self.assertIsNotNone(mos)
        self.assertEqual(mos.shape[2], 3)

        escena = np.full((300, 500, 3), 240, dtype=np.uint8)
        escena[70:112, 90:210] = b1
        det = autodidacta.escanear_pantalla_catalogo(escena, cat)
        self.assertEqual(len(det), 1)
        anotada = autodidacta.anotar_captura(escena, det)
        self.assertEqual(anotada.shape, escena.shape)
        self.assertFalse(np.array_equal(anotada, escena))

    def test_escaneo_catalogo_respeta_tiempo_max_en_catalogo_grande(self):
        import time
        b1 = _boton_sintetico("RUC", (175, 95, 30))
        escena = np.full((600, 900, 3), 240, dtype=np.uint8)
        escena[90:132, 110:230] = b1
        cat = [
            {
                "id": "F1", "firma": "1", "nombre": "campo_ruc", "imagen": b1,
                "punto": (60, 21), "tipo_paso": "plantilla",
                "apariciones": [{"rutina": "plantillas/", "paso": 0, "total": 0, "tipo": "plantilla", "siguiente": ""}],
            },
            *[
                {
                    "id": f"F{i}", "firma": str(i), "nombre": f"Ctrl {i}",
                    "imagen": _boton_sintetico(f"B{i}", ((i * 29) % 200, (i * 53) % 200, (i * 71) % 200)),
                    "punto": (60, 21), "tipo_paso": "clic", "apariciones": [],
                }
                for i in range(2, 120)
            ],
        ]
        t0 = time.monotonic()
        dets = autodidacta.escanear_pantalla_catalogo(escena, cat, tiempo_max=0.6)
        dt = time.monotonic() - t0
        self.assertLess(dt, 2.0)
        self.assertTrue(any(d.id_plantilla == "F1" for d in dets))

    def test_guiar_agente_usa_control_opencv_y_envia_mosaico(self):
        b1 = _boton_sintetico("SIG", (170, 95, 25))
        rut = r.Rutina("Demo flujo", [r.Paso("Siguiente", b1, (40, 20), tipo="clic")])
        escena = np.full((300, 500, 3), 240, dtype=np.uint8)
        escena[80:122, 120:240] = b1  # punto calibrado = (120+40, 80+20) = (160, 100)

        ses = motor.Sesion(MagicMock())
        ses.dormir = lambda _: ses.revisar()
        ses.ventana = MagicMock()
        ses.ventana.capturar.return_value = (escena, (0, 0, 500, 300))

        capturas_enviadas = []
        decisiones = iter([
            agente.interpretar_agente(_json_auto(accion="clic", control_opencv="C1", motivo="Pulsar C1"), 500, 300),
            agente.interpretar_agente(_json_auto(accion="usar_skill", skill="probar_plantilla_opencv",
                                                 parametros='{"id": "F1"}', motivo="Probar F1"), 500, 300),
            agente.interpretar_agente(_json_auto(accion="fin", motivo="Listo"), 500, 300),
        ])

        def fake_consultar(titulo, frame_ia, meta, modelo, historial, activos, contexto,
                           nombres_rutinas, paso_num, limite_actual, advertencia,
                           detecciones_opencv=(), inventario=None, imagenes_extra=()):
            capturas_enviadas.append((paso_num, len(detecciones_opencv), inventario is not None, len(imagenes_extra)))
            return next(decisiones)

        ses.consultar_agente = MagicMock(side_effect=fake_consultar)
        with patch.object(ses, "ejecutar", return_value=(escena, (160, 100), False)) as mock_exec:
            msg = ses.guiar_agente(
                meta="Completa el flujo",
                modelo="qwen3.8-27b-q4kp",
                limite=5,
                automatico=True,
                auto_aumentar=False,
                rutinas_disponibles=[rut],
                autodidacta_activo=True,
            )

        self.assertIn("completó la tarea", msg)
        # Paso 1 recibe 1 detección OpenCV, inventario de flujos y el mosaico visual.
        self.assertEqual(capturas_enviadas[0], (1, 1, True, 1))
        # El clic se ejecutó con la captura LIMPIA (escena) y el punto exacto calibrado por OpenCV (160, 100).
        args_exec = mock_exec.call_args.args
        self.assertTrue(np.array_equal(args_exec[0], escena))
        self.assertEqual(args_exec[2], (160, 100))

    def test_asistente_multimodelo_y_sin_props(self):
        prev_url, prev_mod = asistente.BASE_URL, asistente.MODELO_PREFERIDO
        self.addCleanup(lambda: asistente.configurar(prev_url, prev_mod))

        asistente.configurar("http://127.0.0.1:8181/v1", "gemma-4-31b-heretic-q4km")
        with self.assertRaises(ValueError):
            asistente.configurar("https://externo.example.com/v1")

        def fake_leer(ruta):
            if ruta == "/health":
                return {"status": "ok"}
            if ruta == "/v1/models":
                return {"data": [
                    {"id": "qwen3.8-27b-q4kp", "capabilities": ["completion", "multimodal"],
                     "architecture": {"input_modalities": ["text", "image"]}, "meta": {"n_ctx": 131072}},
                    {"id": "gemma-4-31b-heretic-q4km", "capabilities": ["completion", "multimodal"],
                     "architecture": {"input_modalities": ["text", "image"]}, "meta": {"n_ctx": 65536}},
                ]}
            raise RuntimeError("HTTP 404 en /props")

        with patch.object(asistente, "leer", side_effect=fake_leer):
            srv = asistente._estado()
            self.assertEqual(srv.modelo, "gemma-4-31b-heretic-q4km")
            self.assertTrue(srv.vision)
            self.assertEqual(srv.contexto, 65536)
            self.assertEqual(srv.modelos, ("qwen3.8-27b-q4kp", "gemma-4-31b-heretic-q4km"))


if __name__ == "__main__":
    unittest.main()
