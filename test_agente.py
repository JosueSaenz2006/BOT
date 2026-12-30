"""Pruebas del Agente multipaso, Skills editables, rutas C:\\ y límite progresivo automático."""
import json
from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import MagicMock, patch

import numpy as np
from PIL import Image

import agente
import app
from edicion import EditorSkill
from interfaz import Panel
import motor
import rutinas as r
import skills as sk
import windows as win


def foto_sintetica(ruta, ancho=900, alto=700):
    rng = np.random.default_rng(11)
    arr = rng.integers(0, 256, (alto, ancho, 3), dtype=np.uint8)
    arr[120:420, 120:420] = (40, 190, 230)
    Image.fromarray(arr).save(ruta, format="JPEG")
    return ruta


def json_accion(**campos):
    base = {
        "accion": "clic", "control_opencv": "", "x": 500, "y": 500, "x2": 0, "y2": 0,
        "texto": "", "tecla": "", "delta": 0, "segundos": 0.0,
        "skill": "", "parametros": "", "motivo": "Paso de prueba",
    }
    base.update(campos)
    return json.dumps(base, ensure_ascii=False)


class SkillsYRutas(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=r.BASE)
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.enterContext(patch.object(sk, "SKILLS_DIR", self.tmp / "skills"))
        self.enterContext(patch.object(sk, "PROGRESO_ARCHIVO", self.tmp / "datos" / "progreso.json"))
        self.enterContext(patch.object(r, "DATOS", self.tmp / "datos"))

    def test_analizar_solicitud_rutas_c_y_ruc(self):
        ctx = sk.analizar_solicitud("Saca el certificado del RUC 0190345678001 y guardalo en: C://Certificados/empresa.pdf")
        self.assertEqual(ctx["destino"], r"C:\Certificados\empresa.pdf")
        self.assertEqual(ctx["ruc"], "0190345678001")

        ctx2 = sk.analizar_solicitud("Recorta C:/Fotos/ana.jpg a 500x500 menor a 1mb y guardalo en C://Salida/ana.png")
        self.assertEqual(ctx2["origen"], r"C:\Fotos\ana.jpg")
        self.assertEqual(ctx2["destino"], r"C:\Salida\ana.png")
        self.assertTrue(ctx2["quiere_500"])

        with self.assertRaises(ValueError):
            sk.validar_ruta_local(r"C:\Windows\System32\test.txt")

    def test_crud_skills_markdown_y_seleccion(self):
        lista = sk.cargar_todos()
        slugs = {s.slug for s in lista}
        self.assertEqual(slugs, {"guardar-archivo", "transformar-imagen-500", "navegacion-windows", "autoaprendizaje"})
        self.assertNotIn("consulta-ruc", slugs)

        propio = sk.guardar_skill(sk.Skill(
            slug="subir-facturas",
            nombre="Subir facturas SRI",
            descripcion="Flujo personalizado",
            palabras_clave=["factura", "sri", "xml"],
            instrucciones="1. Abre el portal.\n2. Sube el XML.",
        ))
        self.assertTrue(propio.archivo.is_file())
        recargados = sk.cargar_todos()
        elegidos = sk.seleccionar_relevantes("Sube la factura XML y guárdala en C:\\Facturas", r"C:\Facturas", recargados)
        self.assertIn("subir-facturas", [s.slug for s in elegidos])
        self.assertIn("guardar-archivo", [s.slug for s in elegidos])

        sk.eliminar_skill(propio)
        self.assertFalse(propio.archivo.exists())

    def test_seleccionar_relevantes_prioriza_ruc_13_digitos(self):
        skills_prueba = [
            sk.Skill("guardar-archivo", "Guardar", "", ["guardar", "pdf", "carpeta", "archivo", "exportar"], "1. Guarda"),
            sk.Skill("fases-menu-logos-pdf", "Fases", "", ["fases", "pdf", "logo", "tabla", "menu"], "1. Fases"),
            sk.Skill("flujos-lectura-continuacion", "Flujos", "", ["extrae", "pdf", "tabla", "todo", "carpeta"], "1. Flujos"),
            sk.Skill("navegacion-windows", "Windows", "", ["carpeta", "archivo", "ventana", "guardar"], "1. Win"),
            sk.Skill("autoaprendizaje", "Auto", "", ["extrae", "todo", "pdf", "fases", "archivo"], "1. Auto"),
            sk.Skill("ingreso-ruc-autocompletado", "Ingreso RUC", "", ["amarillo"], "1. Ingresa RUC"),
        ]
        meta_con_ruc = (
            "Extrae todo en fases del menu y tabla, exportar pdf y guardar archivo "
            "en carpeta ventana para 0190345678001"
        )
        elegidos = sk.seleccionar_relevantes(meta_con_ruc, r"C:\Salida", skills_prueba, maximo=4)
        self.assertEqual(len(elegidos), 4)
        self.assertEqual(elegidos[0].slug, "ingreso-ruc-autocompletado")

        # Si el skill está desactivado, no debe incluirse.
        skills_inactivo = [
            sk.Skill(s.slug, s.nombre, s.descripcion, list(s.palabras_clave), s.instrucciones,
                     activo=(s.slug != "ingreso-ruc-autocompletado"))
            for s in skills_prueba
        ]
        elegidos_inactivo = sk.seleccionar_relevantes(meta_con_ruc, r"C:\Salida", skills_inactivo, maximo=4)
        self.assertNotIn("ingreso-ruc-autocompletado", [s.slug for s in elegidos_inactivo])

        # Sin RUC de 13 dígitos (solo 12 dígitos), no debe desplazar skills con mayor coincidencia.
        meta_sin_ruc = meta_con_ruc.replace("0190345678001", "019034567800")
        elegidos_sin = sk.seleccionar_relevantes(meta_sin_ruc, r"C:\Salida", skills_prueba, maximo=4)
        self.assertNotIn("ingreso-ruc-autocompletado", [s.slug for s in elegidos_sin])

    def test_herramientas_locales_y_skill_directo_500(self):
        orig = foto_sintetica(self.tmp / "ana.jpg")
        dest_dir = self.tmp / "salida_carpeta"
        dest_png = dest_dir / "ana_lista.png"

        res_dir = sk.ejecutar_herramienta("preparar_carpeta", {"ruta": str(dest_png)}, {})
        self.assertTrue(res_dir["ok"] and dest_dir.is_dir())

        msg = agente.intentar_skill_directo(
            f"Recorta {orig} a 500x500 y 1mb y guárdalo en {dest_png}",
        )
        self.assertIsNotNone(msg)
        self.assertTrue(dest_png.is_file())
        self.assertLessEqual(dest_png.stat().st_size, r.MAX_BYTES)
        self.assertEqual(r.leer_png(dest_png).shape[:2], (500, 500))

        verif = sk.ejecutar_herramienta("verificar_archivo", {"ruta": str(dest_png)}, {})
        self.assertTrue(verif["existe"])

        copia_dest = self.tmp / "movido" / "final.png"
        mov = sk.ejecutar_herramienta("mover_archivo", {"origen": str(dest_png), "destino": str(copia_dest)}, {})
        self.assertTrue(mov["ok"] and copia_dest.is_file() and not dest_png.exists())

        prog = sk.cargar_progreso()
        self.assertEqual(prog.sesiones_completadas, 1)

    def test_progresion_aumenta_con_el_tiempo(self):
        prog = sk.cargar_progreso()
        self.assertEqual(prog.limite_actual, 20)
        for _ in range(4):
            prog.registrar_exito(25)
        recargado = sk.cargar_progreso()
        self.assertGreaterEqual(recargado.limite_actual, 40)
        self.assertGreater(recargado.nivel, 1)


class AgenteMultipaso(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=r.BASE)
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.enterContext(patch.object(sk, "SKILLS_DIR", self.tmp / "skills"))
        self.enterContext(patch.object(sk, "PROGRESO_ARCHIVO", self.tmp / "datos" / "progreso.json"))
        self.enterContext(patch.object(r, "DATOS", self.tmp / "datos"))

    def test_interpretar_y_solicitud_agente(self):
        acc = agente.interpretar_agente(json_accion(
            accion="escribir", x=250, y=500, texto=r"C:\Salida\doc.pdf", tecla="return", motivo="Escribir ruta",
        ), 1001, 501)
        self.assertEqual(acc.punto, (250, 250))
        self.assertEqual(acc.tecla, "enter")
        self.assertEqual(acc.texto, r"C:\Salida\doc.pdf")

        acc_sk = agente.interpretar_agente(json_accion(
            accion="usar_skill", skill="verificar_archivo", parametros='{"ruta": "C:\\\\Temp\\\\a.pdf"}',
        ), 800, 600)
        self.assertEqual(acc_sk.parametros["ruta"], r"C:\Temp\a.pdf")

        with self.assertRaises(ValueError):
            agente.interpretar_agente(json_accion(accion="borrar_disco"), 800, 600)

        frame = np.full((200, 300, 3), 180, dtype=np.uint8)
        req = agente.solicitud_agente(frame, "Guardar en C:\\Temp", "qwen", ["Paso 1"],
                                      sk.cargar_todos()[:2], {"destino": r"C:\Temp"}, ["Consulta por RUC"], 1, 20)
        self.assertTrue(req["stream"])
        self.assertIn("Skills activos", req["messages"][0]["content"])

    def test_solicitud_agente_codifica_jpeg_principal_1280_q85(self):
        import base64
        import cv2 as cv

        rng = np.random.default_rng(7)
        frame = rng.integers(0, 256, (1080, 1920, 3), dtype=np.uint8)
        extra = rng.integers(0, 256, (1080, 1920, 3), dtype=np.uint8)
        req = agente.solicitud_agente(
            frame, "Ingresa RUC 0190345678001", "qwen", [], [], {}, [], 1, 20,
            imagenes_extra=[extra],
        )
        contenido = req["messages"][1]["content"]
        prefijo = "data:image/jpeg;base64,"
        url_principal = contenido[1]["image_url"]["url"]
        self.assertTrue(url_principal.startswith(prefijo))
        raw_principal = base64.b64decode(url_principal[len(prefijo):])
        dec_principal = cv.imdecode(np.frombuffer(raw_principal, np.uint8), cv.IMREAD_COLOR)
        self.assertEqual(dec_principal.shape[:2], (720, 1280))

        esperado_img = cv.resize(frame, (1280, 720), interpolation=cv.INTER_AREA)
        ok_85, buf_85 = cv.imencode(".jpg", esperado_img, [int(cv.IMWRITE_JPEG_QUALITY), 85])
        self.assertTrue(ok_85)
        self.assertEqual(raw_principal, buf_85.tobytes())

        # Las imágenes extra (mosaico) conservan el límite de 1024 px.
        url_extra = contenido[2]["image_url"]["url"]
        raw_extra = base64.b64decode(url_extra[len(prefijo):])
        dec_extra = cv.imdecode(np.frombuffer(raw_extra, np.uint8), cv.IMREAD_COLOR)
        self.assertEqual(max(dec_extra.shape[:2]), 1024)

    def test_agente_supera_20_pasos_automaticamente_y_continua_tras_manual(self):
        # Simular una tarea larga de 24 pasos: empieza en límite 20 y se amplía automáticamente a 30.
        dest_file = self.tmp / "certificados" / "empresa.pdf"
        ses = motor.Sesion(MagicMock())
        ses.dormir = lambda _: ses.revisar()
        ses.confirmar = MagicMock(return_value=False)

        contador = [0]
        def frame_cambiante():
            # Cada paso cambia ligeramente el frame para simular progreso real en pantalla.
            contador[0] += 1
            img = np.full((300, 500, 3), (contador[0] * 9) % 240, dtype=np.uint8)
            img[40:90, 40:140] = (20, 210, 180)
            return img, (0, 0, 500, 300)

        ses.ventana = MagicMock()
        ses.ventana.capturar.side_effect = frame_cambiante
        ses.ventana.verificar.side_effect = lambda rect, pt: (rect[0]+pt[0], rect[1]+pt[1])
        puntero = [0, 0]

        acciones = [
            agente.interpretar_agente(json_accion(accion="usar_skill", skill="preparar_carpeta",
                                                  parametros=json.dumps({"ruta": str(dest_file)})), 500, 300),
        ]
        # 18 clics variados
        for i in range(18):
            acciones.append(agente.interpretar_agente(
                json_accion(accion="clic", x=100 + (i * 40) % 700, y=200 + (i * 25) % 500, motivo=f"Paso {i+2}"),
                500, 300))
        # Paso 20: pausa manual (captcha) -> debe pausar y CONTINUAR
        acciones.append(agente.interpretar_agente(json_accion(accion="manual", motivo="Resuelve captcha"), 500, 300))
        # Pasos 21..24 (requiere ampliación automática de 20 -> 30!)
        acciones.append(agente.interpretar_agente(
            json_accion(accion="escribir", x=0, y=0, texto=str(dest_file), tecla="enter", motivo="Ruta archivo"),
            500, 300))
        acciones.append(agente.interpretar_agente(json_accion(accion="scroll", x=500, y=500, delta=-3, motivo="Bajar"), 500, 300))
        acciones.append(agente.interpretar_agente(json_accion(accion="tecla", tecla="ctrl+s", motivo="Guardar"), 500, 300))
        acciones.append(agente.interpretar_agente(json_accion(accion="fin", motivo="Certificado guardado"), 500, 300))

        it = iter(acciones)
        ses.consultar_agente = MagicMock(side_effect=lambda *a, **kw: next(it))

        with patch.object(win, "cursor", lambda: tuple(puntero)), \
                patch.object(win, "mover", lambda p: puntero.__setitem__(slice(None), p)), \
                patch.object(win, "clic") as mock_clic, \
                patch.object(win, "scroll") as mock_scroll, \
                patch.object(win, "enviar_tecla") as mock_tecla, \
                patch.object(ses, "introducir") as mock_intro:
            # En automático, la verificación visual de clic no debe fallar por el frame cambiante simulado.
            with patch.object(ses, "ejecutar", side_effect=lambda f, rc, pt, *a, **k: (mock_clic(), (f, pt, False))[1]):
                resultado = ses.guiar_agente(
                    meta=f"Saca el certificado y guárdalo en {dest_file}",
                    modelo="qwen-test",
                    limite=0,  # Usa progresivo (20) y amplía automáticamente a 30.
                    automatico=True,
                    auto_aumentar=True,
                    destino=str(dest_file),
                )

        self.assertIn("completó la tarea", resultado)
        self.assertTrue(dest_file.parent.is_dir())
        self.assertEqual(mock_clic.call_count, 18)
        ses.confirmar.assert_called_once()  # Solo se pidió F8 en el paso manual, no en los 18 clics.
        mock_intro.assert_called_once()
        mock_scroll.assert_called_once_with(-3)
        self.assertGreaterEqual(mock_tecla.call_count, 2)  # enter + ctrl+s
        # El progreso guardado debe reflejar el avance automático.
        prog = sk.cargar_progreso()
        self.assertEqual(prog.sesiones_completadas, 1)
        self.assertGreaterEqual(prog.pasos_exitosos, 20)


class InterfazSkillsYAgente(unittest.TestCase):
    def test_pestana_skills_y_editor_ventana_unica(self):
        tmp = tempfile.TemporaryDirectory(dir=r.BASE)
        self.addCleanup(tmp.cleanup)
        carpeta = Path(tmp.name)
        with patch.object(r, "DATOS", carpeta / "datos"), \
                patch.object(sk, "SKILLS_DIR", carpeta / "skills"), \
                patch.object(sk, "PROGRESO_ARCHIVO", carpeta / "datos" / "progreso.json"):
            root = tk.Tk()
            try:
                panel = Panel(root)
                root.update()
                with patch.object(panel, "conectar"):
                    panel.tab(1)
                    root.update()
                    self.assertEqual(panel.limite_elegido(), 0)  # Auto progresivo por defecto
                    panel.tab(2)
                    root.update()
                    inicial = len(panel.skills)
                    self.assertGreaterEqual(inicial, 4)

                    ed = EditorSkill(panel)
                    ed.nombre.set("Descargar PDF portal")
                    ed.descripcion.set("Guarda PDFs en C:\\PDFs")
                    ed.claves.set("pdf, portal, descarga")
                    ed.guardar()
                    root.update()
                    self.assertEqual(len(panel.skills), inicial + 1)

                    panel.alternar_skill()
                    panel.duplicar_skill()
                    self.assertEqual(len(panel.skills), inicial + 2)
                    self.assertEqual(len(panel.vistas), 1)
                    self.assertFalse(any(isinstance(w, tk.Toplevel) for w in root.winfo_children()))
            finally:
                panel.soltar.cerrar()
                root.destroy()


if __name__ == "__main__":
    unittest.main()
