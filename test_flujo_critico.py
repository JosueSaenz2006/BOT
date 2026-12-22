"""Pruebas críticas para guardado Save As, autocompletado RUC, pausa/F12, velocidad y logs."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import cv2 as cv
import numpy as np

import agente
import asistente
import entrenamiento
import motor
import skills as sk
import vision
import windows as win


def _frame_con_boton(alto=400, ancho=640, fondo=(30, 30, 30), boton_pos=(200, 150)):
    frame = np.full((alto, ancho, 3), fondo, dtype=np.uint8)
    bx, by = boton_pos
    cv.rectangle(frame, (bx - 60, by - 30), (bx + 60, by + 30), (220, 160, 80), -1)
    cv.putText(frame, "OK", (bx - 18, by + 7), cv.FONT_HERSHEY_SIMPLEX, 0.8, (20, 20, 20), 2)
    return frame


def _frame_con_sugerencia(alto=400, ancho=720, campo=(300, 120), texto=True):
    frame = np.full((alto, ancho, 3), (245, 245, 245), dtype=np.uint8)
    # Recuadro amarillo claro (BGR: B=165, G=244, R=255) debajo del campo.
    x0, y0, x1, y1 = 80, campo[1] + 22, 580, campo[1] + 74
    cv.rectangle(frame, (x0, y0), (x1, y1), (165, 244, 255), -1)
    cv.rectangle(frame, (x0, y0), (x1, y1), (90, 210, 240), 2)
    if texto:
        cv.putText(frame, "177385 - 1792500354001 - SERVICIOS", (x0 + 14, y0 + 32),
                   cv.FONT_HERSHEY_SIMPLEX, 0.55, (30, 30, 30), 1, cv.LINE_AA)
    return frame


class FlujoCriticoTests(unittest.TestCase):
    def test_modo_agente_tolera_cambio_de_fondo(self):
        antes = _frame_con_boton(fondo=(30, 30, 30))
        despues = _frame_con_boton(fondo=(110, 110, 110))
        rect = (0, 0, 640, 400)
        punto = (200, 150)

        sesion = motor.Sesion(lambda *a, **k: None)
        sesion.ventana = MagicMock()
        sesion.ventana.capturar.return_value = (despues, rect)
        sesion.ventana.verificar.side_effect = lambda r, p: (r[0] + p[0], r[1] + p[1])
        sesion.ventana.ultima_mascara = None

        with patch.object(win, "mover"), patch.object(win, "cursor", return_value=punto), \
                patch.object(win, "clic"):
            # En modo legacy ia=True debe fallar si cambió el fondo global.
            with self.assertRaisesRegex(RuntimeError, "La pantalla cambió"):
                sesion.ejecutar(antes, rect, punto, "Botón", manual=False, ia=True, modo_agente=False)
            # En modo agente debe completar mientras la zona del botón siga igual.
            _, pt_res, _ = sesion.ejecutar(antes, rect, punto, "Botón", manual=False, ia=True, modo_agente=True)
            self.assertEqual(pt_res, punto)

    def test_detectar_sugerencia_amarilla(self):
        campo = (300, 120)
        con_texto = _frame_con_sugerencia(campo=campo, texto=True)
        sin_texto = _frame_con_sugerencia(campo=campo, texto=False)
        vacio = np.full((400, 720, 3), (245, 245, 245), dtype=np.uint8)

        pt = vision.detectar_sugerencia_amarilla(con_texto, campo)
        self.assertIsNotNone(pt)
        self.assertTrue(80 <= pt[0] <= 580)
        self.assertTrue(campo[1] + 22 <= pt[1] <= campo[1] + 74)
        self.assertIsNone(vision.detectar_sugerencia_amarilla(sin_texto, campo))
        self.assertIsNone(vision.detectar_sugerencia_amarilla(vacio, campo))

    def test_ingresar_con_sugerencia_recupera_ultimo_digito(self):
        campo = (300, 120)
        rect = (0, 0, 720, 400)
        sin_lista = np.full((400, 720, 3), (245, 245, 245), dtype=np.uint8)
        con_lista = _frame_con_sugerencia(campo=campo, texto=True)
        estado = {"reintentado": False}

        def capturar_sim():
            return (con_lista if estado["reintentado"] else sin_lista), rect

        def teclear_sim(ch):
            if ch == "1":
                estado["reintentado"] = True

        sesion = motor.Sesion(lambda *a, **k: None)
        sesion.ventana = MagicMock()
        sesion.ventana.capturar.side_effect = capturar_sim
        sesion.ventana.verificar.side_effect = lambda r, p: (r[0] + p[0], r[1] + p[1])

        clics = []
        with patch.object(win, "mover"), patch.object(win, "cursor", return_value=campo), \
                patch.object(win, "clic", side_effect=lambda: clics.append(True)), \
                patch.object(win, "enviar_tecla") as mock_tecla, \
                patch.object(win, "teclear_caracter_real", side_effect=teclear_sim) as mock_real, \
                patch.object(motor.portapapeles, "temporal") as mock_clip, \
                patch.object(sesion, "dormir", return_value=None):
            mock_clip.return_value.__enter__.return_value = True
            with patch.object(win, "control_v"):
                msg = sesion.ingresar_con_sugerencia(sin_lista, rect, campo, "1792500354001", "RUC")

        self.assertIn("seleccionada", msg)
        mock_real.assert_called_with("1")
        self.assertTrue(any(c.args == ("retroceso",) for c in mock_tecla.call_args_list))
        self.assertGreaterEqual(len(clics), 2)

    def test_resolver_ruta_guardado_y_colisiones(self):
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp) / "Certificados"
            carpeta.mkdir()
            ctx = sk.analizar_solicitud(
                f"Saca el RUC 1792500354001 y guárdalo en {carpeta} como cert_{{ruc}}.pdf",
                destino_ui=str(carpeta),
                nombres_ui="cert_{ruc}.pdf, resumen:invalido?.pdf",
            )
            self.assertEqual(ctx["carpeta_destino"], str(carpeta))
            r1 = sk.resolver_ruta_guardado(ctx, indice=0)
            self.assertEqual(r1, carpeta / "cert_1792500354001.pdf")
            r1.write_bytes(b"%PDF-1.4")
            r1_dup = sk.resolver_ruta_guardado(ctx, indice=0)
            self.assertEqual(r1_dup, carpeta / "cert_1792500354001_2.pdf")

            r2 = sk.resolver_ruta_guardado(ctx, indice=1)
            self.assertNotIn(":", r2.name)
            self.assertNotIn("?", r2.name)
            self.assertTrue(r2.name.endswith(".pdf"))

            r_ext = sk.resolver_ruta_guardado(ctx, sugerido="informe_final")
            self.assertEqual(r_ext, carpeta / "informe_final.pdf")

    def test_guardar_en_dialogo_windows_confirma_archivo(self):
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "salida" / "reporte.pdf"
            sesion = motor.Sesion(lambda *a, **k: None)

            def enviar_enter(tecla):
                if tecla == "enter":
                    destino.parent.mkdir(parents=True, exist_ok=True)
                    destino.write_bytes(b"%PDF-1.4 prueba")

            with patch.object(win, "dialogo_guardar_activo", return_value=(1234, "Save As")), \
                    patch.object(win, "buscar_campo_nombre_dialogo", return_value=(400, 620)), \
                    patch.object(win, "cursor", return_value=(400, 620)), \
                    patch.object(win, "mover"), patch.object(win, "clic"), \
                    patch.object(win, "enviar_tecla", side_effect=enviar_enter), \
                    patch.object(win, "control_v"), \
                    patch.object(motor.portapapeles, "temporal") as mock_clip, \
                    patch.object(sesion, "dormir", return_value=None):
                mock_clip.return_value.__enter__.return_value = True
                ok, msg = sesion.guardar_en_dialogo_windows(destino, "Guardar")

            self.assertTrue(ok)
            self.assertIn("reporte.pdf", msg)
            self.assertTrue(destino.is_file())

    def test_agente_guardar_dialogo_y_jpeg(self):
        raw = json.dumps({
            "accion": "guardar_dialogo",
            "control_opencv": "",
            "x": 0, "y": 0, "x2": 0, "y2": 0,
            "texto": "",
            "tecla": "",
            "delta": 0,
            "segundos": 0,
            "skill": "",
            "parametros": "",
            "motivo": "Guardar PDF en carpeta destino",
        })
        acc = agente.interpretar_agente(raw, 1280, 720)
        self.assertEqual(acc.accion, "guardar_dialogo")
        self.assertEqual(acc.texto, "")

        frame = _frame_con_boton()
        req = agente.solicitud_agente(
            frame, "Guardar PDF", "modelo-x", [], [],
            {"destino": "C:\\Temp", "carpeta_destino": "C:\\Temp", "nombres_archivos": ["a.pdf"]},
            [], 1, 20, estado_dialogo={"titulo": "Save As"},
        )
        img_url = req["messages"][1]["content"][1]["image_url"]["url"]
        self.assertTrue(img_url.startswith("data:image/jpeg;base64,"))
        carga = json.loads(req["messages"][1]["content"][0]["text"])
        self.assertEqual(carga["dialogo_guardar_activo"]["titulo"], "Save As")

    def test_cache_estado_rapido_asistente(self):
        asistente.invalidar_cache()
        srv = asistente.Servidor("qwen-test", 32768, True, ("qwen-test",))
        with patch.object(asistente, "_estado", return_value=srv) as mock_est:
            self.assertEqual(asistente.estado_rapido("qwen-test"), srv)
            self.assertEqual(asistente.estado_rapido("qwen-test"), srv)
            self.assertEqual(mock_est.call_count, 1)
            asistente.invalidar_cache()
            self.assertEqual(asistente.estado_rapido("qwen-test"), srv)
            self.assertEqual(mock_est.call_count, 2)
        asistente.invalidar_cache()

    def test_entrenamiento_registro_archivos(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(entrenamiento, "CARPETA_ENTRENAMIENTO", Path(tmp)):
                reg = entrenamiento.RegistroEntrenamiento(
                    "Descargar PDF", modelo="qwen-vl", destino="C:\\Out",
                    nombres_archivos="a.pdf", activo=True,
                )
                frame = _frame_con_boton()
                frame_ia = frame.copy()
                cv.rectangle(frame_ia, (10, 10), (40, 40), (84, 225, 197), 2)
                reg.registrar_paso(
                    1, frame, frame_ia, [{"id": "C1"}],
                    {"accion": "clic", "motivo": "Abrir diálogo"}, "ok", latencia_ms=340,
                )
                reg.finalizar("completado", "Todo guardado", pasos_ok=1)

                self.assertTrue((reg.carpeta / "sesion.json").is_file())
                self.assertTrue((reg.carpeta / "capturas" / "paso_001.jpg").is_file())
                self.assertTrue((reg.carpeta / "capturas" / "paso_001_radar.jpg").is_file())
                self.assertTrue((reg.carpeta / "eventos.jsonl").is_file())
                self.assertTrue((reg.carpeta / "flujo_aprendido.json").is_file())
                self.assertTrue((Path(tmp) / "ejecuciones.log").is_file())
                self.assertTrue((Path(tmp) / "dataset_sft.jsonl").is_file())

                res = entrenamiento.resumen_entrenamiento()
                self.assertEqual(res["sesiones"], 1)
                self.assertEqual(res["muestras_sft"], 1)

    def test_guiar_agente_reintenta_si_cambia_parche(self):
        frame = _frame_con_boton()
        respuestas = [
            agente.AccionAgente("clic", (200, 150), (0, 0), "", "", 0, 0, "", {}, "Pulsa OK"),
            agente.AccionAgente("clic", (200, 150), (0, 0), "", "", 0, 0, "", {}, "Reintenta OK"),
            agente.AccionAgente("fin", (0, 0), (0, 0), "", "", 0, 0, "", {}, "Listo"),
        ]
        sesion = motor.Sesion(lambda *a, **k: None)
        sesion.ventana = MagicMock()
        sesion.ventana.capturar.return_value = (frame, (0, 0, 640, 400))
        sesion.ventana.verificar.side_effect = lambda r, p: (r[0] + p[0], r[1] + p[1])

        llamadas = {"n": 0}

        def ejecutar_sim(*a, **kw):
            llamadas["n"] += 1
            if llamadas["n"] == 1:
                raise RuntimeError("El control cambió antes del clic. Vuelve a buscarlo.")
            return frame, (200, 150), False

        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(entrenamiento, "CARPETA_ENTRENAMIENTO", Path(tmp)), \
                    patch.object(sesion, "consultar_agente", side_effect=respuestas), \
                    patch.object(sesion, "ejecutar", side_effect=ejecutar_sim), \
                    patch.object(sesion, "dormir", return_value=None), \
                    patch.object(win, "dialogo_guardar_activo", return_value=None), \
                    patch.object(sk, "cargar_progreso") as mock_prog:
                mock_prog.return_value = sk.ProgresoAgente()
                with patch.object(sk, "guardar_progreso"):
                    res = sesion.guiar_agente(
                        "Pulsa OK", "modelo-test", limite=10,
                        automatico=True, autodidacta_activo=False,
                    )
            self.assertIn("complet", res.lower())
            self.assertEqual(llamadas["n"], 2)

    def test_multiples_instancias_logopdf_y_mas_de_12_controles(self):
        frame = np.full((620, 820, 3), (248, 248, 248), dtype=np.uint8)
        entradas = []
        # 14 iconos distintos simulando las 14 fases del menú lateral.
        for idx in range(14):
            icono = np.full((18, 18, 3), (245, 245, 245), dtype=np.uint8)
            color = ((idx * 37) % 200 + 20, (idx * 73) % 200 + 20, (idx * 113) % 200 + 20)
            cv.rectangle(icono, (2, 2), (15, 15), color, 2)
            cv.line(icono, (3, 3 + (idx % 10)), (14, 14 - (idx % 9)), (15, 15, 15), 2)
            cv.circle(icono, (6 + (idx % 6), 6 + ((idx * 3) % 6)), 2, (10, 40, 190), -1)
            y_pos = 25 + idx * 38
            frame[y_pos:y_pos + 18, 16:34] = icono
            entradas.append((f"F{idx + 1}", f"fase_{idx + 1:02d}", "plantillas/", "plantilla", "", icono, (9, 9)))

        # Plantilla LOGOPDF repetida en 4 filas de la tabla derecha.
        logo_pdf = np.full((20, 20, 3), (250, 250, 250), dtype=np.uint8)
        cv.rectangle(logo_pdf, (2, 2), (17, 9), (35, 35, 210), -1)
        cv.putText(logo_pdf, "P", (5, 17), cv.FONT_HERSHEY_SIMPLEX, 0.45, (30, 30, 190), 1)
        ys_filas = [110, 170, 230, 290]
        for y_f in ys_filas:
            frame[y_f:y_f + 20, 520:540] = logo_pdf
        entradas.append(("F15", "LOGOPDF", "plantillas/", "plantilla", "", logo_pdf, (10, 10)))

        dets = vision.escanear_candidatos(frame, entradas)
        self.assertEqual(len(dets), 18)
        dets_pdf = sorted([d for d in dets if d.nombre == "LOGOPDF"], key=lambda d: d.punto[1])
        self.assertEqual(len(dets_pdf), 4)
        for d_pdf, y_esp in zip(dets_pdf, ys_filas):
            self.assertAlmostEqual(d_pdf.punto[1], y_esp + 10, delta=2)

        # Verificar que probar_plantilla_opencv enumera las 4 instancias en vez de fallar por Ambiguo.
        catalogo_mock = [{
            "id": "F15", "firma": "20x20:pdf", "nombre": "LOGOPDF",
            "imagen": logo_pdf, "punto": (10, 10), "tipo_paso": "plantilla", "apariciones": [],
        }]
        respuestas = [
            agente.AccionAgente("usar_skill", (0, 0), (0, 0), "", "", 0, 0,
                                "probar_plantilla_opencv", {"nombre": "LOGOPDF"}, "Listar PDFs"),
            agente.AccionAgente("fin", (0, 0), (0, 0), "", "", 0, 0, "", {}, "Listo"),
        ]
        historiales_vistos = []

        def fake_consultar(titulo, frame_ia, meta, modelo, historial, *rest, **kw):
            historiales_vistos.append(list(historial))
            return respuestas.pop(0)

        sesion = motor.Sesion(lambda *a, **k: None)
        sesion.ventana = MagicMock()
        sesion.ventana.capturar.return_value = (frame, (0, 0, 820, 620))
        sesion.ventana.verificar.side_effect = lambda r, p: (r[0] + p[0], r[1] + p[1])

        with patch.object(motor.autodidacta, "construir_catalogo_visual", return_value=catalogo_mock), \
                patch.object(sesion, "consultar_agente", side_effect=fake_consultar), \
                patch.object(sesion, "dormir", return_value=None), \
                patch.object(win, "dialogo_guardar_activo", return_value=None), \
                patch.object(sk, "cargar_progreso", return_value=sk.ProgresoAgente()), \
                patch.object(sk, "guardar_progreso"):
            sesion.guiar_agente("Listar LOGOPDF", "modelo-test", limite=5, automatico=True, autodidacta_activo=True)

        self.assertTrue(any("4 instancia(s)" in h for h in historiales_vistos[-1]))


if __name__ == "__main__":
    unittest.main()
