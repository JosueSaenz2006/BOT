"""Pruebas de recortes 500×500 ≤ 1 MB, escritorio/diálogos, arrastre y movilidad UI."""
import json
from pathlib import Path
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import MagicMock, patch

import cv2 as cv
import numpy as np
from PIL import Image

import app
from edicion import CrearRutina, EditorPaso, TransformadorImagen
from interfaz import Panel
import motor
import recortes
import rutinas as r
import windows as win


def crear_imagen_sintetica(ruta, ancho=1200, alto=900, formato="JPEG"):
    rng = np.random.default_rng(42)
    arr = rng.integers(0, 256, (alto, ancho, 3), dtype=np.uint8)
    # Dibujar un patrón con contraste para superar sin_detalle.
    arr[100:400, 100:400] = (20, 180, 240)
    arr[200:300, 200:300] = (15, 30, 50)
    Image.fromarray(arr).save(ruta, format=formato)
    return ruta


class Recortes500(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=r.BASE)
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def test_modos_cuadrado_completa_y_libre(self):
        jpg = crear_imagen_sintetica(self.tmp / "foto_ana.jpg", 1200, 800, "JPEG")
        paso_c, raw_c = recortes.adaptar_imagen(jpg, recortes.CUADRADO)
        self.assertEqual(paso_c.imagen.shape[:2], (500, 500))
        self.assertLessEqual(len(raw_c), r.MAX_BYTES)
        self.assertEqual(paso_c.punto, (250, 250))

        paso_all, raw_all = recortes.adaptar_imagen(jpg, recortes.COMPLETA)
        self.assertEqual(paso_all.imagen.shape[:2], (500, 500))
        self.assertLessEqual(len(raw_all), r.MAX_BYTES)
        # Bordes superior/inferior deben tener relleno blanco en 1200x800 encajado en 500x500.
        self.assertTrue((paso_all.imagen[0, 250] == 255).all())

        rec = recortes.Recorte.de_archivo(jpg, recortes.LIBRE)
        rec.seleccionar((100, 100), (900, 500))
        paso_l, raw_l = rec.resultado_con_peso()
        self.assertEqual(paso_l.imagen.shape[:2], (250, 500))
        self.assertLessEqual(len(raw_l), r.MAX_BYTES)

    def test_garantia_limite_peso_bajo_ruido(self):
        rng = np.random.default_rng(7)
        ruido = rng.integers(0, 256, (500, 500, 3), dtype=np.uint8)
        bgr, raw = recortes.codificar_cumpliendo(ruido, limite=120_000)
        self.assertLessEqual(len(raw), 120_000)
        h, w = bgr.shape[:2]
        self.assertTrue(r.MIN_LADO <= w <= r.MAX_LADO and r.MIN_LADO <= h <= r.MAX_LADO)

    def test_rotar_mover_y_redimensionar_esquinas(self):
        jpg = crear_imagen_sintetica(self.tmp / "vertical.jpg", 800, 600, "JPEG")
        rec = recortes.Recorte.de_archivo(jpg, recortes.CUADRADO)
        self.assertEqual(rec.caja, (100, 0, 700, 600))
        rec.mover(rec.caja, 500, 0)
        self.assertEqual(rec.caja, (200, 0, 800, 600))
        rec.redimensionar_esquina("nw", 400, 200)
        a, b, x, y = rec.caja
        self.assertEqual(x - a, y - b)
        self.assertEqual((x, y), (800, 600))
        rec.rotar(True)
        self.assertEqual(rec.imagen.size, (600, 800))
        self.assertEqual(rec.caja, (0, 100, 600, 700))

    def test_guardar_manual_y_exportar(self):
        jpg = crear_imagen_sintetica(self.tmp / "ana.jpg", 900, 900, "JPEG")
        paso, _ = recortes.adaptar_imagen(jpg, recortes.CUADRADO)
        destino = self.tmp / "sub" / "para_subir"
        guardado, peso = recortes.guardar_en(paso, destino)
        self.assertEqual(guardado.suffix, ".png")
        self.assertTrue(guardado.is_file())
        self.assertLessEqual(peso, r.MAX_BYTES)
        img = r.leer_png(guardado)
        self.assertEqual(img.shape[:2], (500, 500))

        with patch.object(r, "DATOS", self.tmp):
            p1, _ = recortes.exportar(paso, nombre="foto ana")
            p2, _ = recortes.exportar(paso, nombre="foto ana")
            self.assertNotEqual(p1, p2)
            self.assertTrue(p1.is_file() and p2.is_file())


class EscritorioYAcciones(unittest.TestCase):
    def test_json_v2_nuevas_acciones(self):
        tmp = tempfile.TemporaryDirectory(dir=r.BASE)
        self.addCleanup(tmp.cleanup)
        img = np.zeros((40, 80, 3), dtype=np.uint8)
        img[8:32, 12:68] = (200, 220, 50)
        pasos = [
            r.Paso("Abrir carpeta", img, (40, 20), tipo="doble_clic"),
            r.Paso("Menú archivo", img, (40, 20), tipo="clic_derecho"),
            r.Paso("Arrastrar foto", img, (40, 20), tipo="arrastrar", destino=(700, 420)),
            r.Paso("Confirmar guardado", tipo="tecla", tecla="enter"),
        ]
        with patch.object(r, "DATOS", Path(tmp.name)):
            rutina = r.Rutina("Acciones escritorio", pasos)
            rutina.guardar()
            cargada = r.cargar(rutina.archivo)
            self.assertEqual([p.tipo for p in cargada.pasos], ["doble_clic", "clic_derecho", "arrastrar", "tecla"])
            self.assertEqual(cargada.pasos[2].destino, (700, 420))
            self.assertEqual(cargada.pasos[3].tecla, "enter")
            self.assertNotIn(r.clave("Arrastrar foto"), r.catalogo([cargada]))

        with self.assertRaises(ValueError):
            r.Paso("Sin destino", img, (10, 10), tipo="arrastrar").validar()
        with self.assertRaises(ValueError):
            r.Paso("Tecla mala", tipo="tecla", tecla="alt+f4").validar()

    def test_pantalla_enmascara_panel_y_bloquea_autoclic(self):
        pantalla = win.Pantalla(propia_hwnd=999)
        pantalla.propia_hwnd = 999
        frame_blanco = np.full((300, 400, 3), 255, dtype=np.uint8)
        with patch.object(win, "pantalla_virtual", return_value=(0, 0, 400, 300)), \
                patch.object(win, "capturar_pantalla_rect", return_value=frame_blanco.copy()), \
                patch.object(win, "rect_ventana", return_value=(10, 20, 110, 70)), \
                patch.object(win.u, "IsWindowVisible", return_value=1), \
                patch.object(win.u, "IsIconic", return_value=0):
            captura, rect = pantalla.capturar()
            self.assertEqual(rect, (0, 0, 400, 300))
            self.assertTrue((captura[25, 25] == (25, 16, 11)).all())
            self.assertTrue((captura[200, 200] == 255).all())

        with patch.object(win, "sobre", return_value=999), patch.object(win, "proceso", return_value=pantalla.propia_pid):
            with self.assertRaises(RuntimeError):
                pantalla.verificar((0, 0, 400, 300), (50, 50))

        with patch.object(win, "sobre", return_value=777), patch.object(win, "proceso", return_value=pantalla.propia_pid + 1):
            self.assertEqual(pantalla.verificar((10, 20, 400, 300), (50, 60)), (60, 80))

    def test_ventana_sigue_dialogos_y_tolera_tooltips(self):
        with patch.object(win, "activa", return_value=100), \
                patch.object(win, "proceso", side_effect=lambda h: 42 if h in (100, 200) else 99), \
                patch.object(win.u, "IsIconic", return_value=0), \
                patch.object(win.u, "IsWindowVisible", return_value=1), \
                patch.object(win, "posicion", return_value=(0, 0, 800, 600)):
            v = win.Ventana(100, seguir_dialogos=True)

        # Ahora se abre un diálogo Guardar como (#32770) propiedad de la ventana 100.
        with patch.object(win, "activa", return_value=200), \
                patch.object(win, "proceso", return_value=42), \
                patch.object(win.u, "GetWindow", return_value=100), \
                patch.object(win.u, "IsIconic", return_value=0), \
                patch.object(win.u, "IsWindowVisible", return_value=1), \
                patch.object(win, "posicion", return_value=(120, 80, 500, 400)):
            self.assertEqual(v.comprobar(), (120, 80, 500, 400))
            self.assertEqual(v.actual, 200)

        # Tooltip encima del botón durante la verificación no debe tumbar el clic.
        with patch.object(win, "activa", return_value=200), \
                patch.object(win, "proceso", return_value=42), \
                patch.object(win.u, "GetWindow", return_value=100), \
                patch.object(win.u, "IsIconic", return_value=0), \
                patch.object(win.u, "IsWindowVisible", return_value=1), \
                patch.object(win, "posicion", return_value=(120, 80, 500, 400)), \
                patch.object(win.u, "WindowFromPoint", return_value=888), \
                patch.object(win, "raiz", return_value=888), \
                patch.object(win, "clase", return_value="tooltips_class32"):
            self.assertEqual(v.verificar((120, 80, 500, 400), (50, 50)), (170, 130))

    def test_clic_arrastrar_y_tecla_sueltan_siempre(self):
        enviados = []
        with patch.object(win, "enviar", side_effect=lambda ev, verificar_teclas=True: enviados.append((ev, verificar_teclas))):
            win.clic(0)
            self.assertEqual(len(enviados), 2)
            self.assertTrue(enviados[0][1])
            self.assertFalse(enviados[1][1])
            self.assertEqual(enviados[0][0][0].entrada.mouse.flags, 2)
            self.assertEqual(enviados[1][0][0].entrada.mouse.flags, 4)

        # Arrastrar interrumpido a mitad debe liberar el botón izquierdo en finally.
        enviados.clear()
        puntos = []
        def cortar():
            if len(puntos) >= 3:
                raise motor.Detenido
        with patch.object(win, "enviar", side_effect=lambda ev, verificar_teclas=True: enviados.append((ev, verificar_teclas))), \
                patch.object(win, "mover", side_effect=lambda p: puntos.append(p)):
            with self.assertRaises(motor.Detenido):
                win.arrastrar((10, 10), (200, 200), pasos=6, pausa=0, revisar=cortar)
        self.assertEqual(enviados[0][0][0].entrada.mouse.flags, 2)
        self.assertEqual(enviados[-1][0][0].entrada.mouse.flags, 4)
        self.assertFalse(enviados[-1][1])

        enviados.clear()
        with patch.object(win, "enviar", side_effect=lambda ev, verificar_teclas=True: enviados.append(ev)):
            win.enviar_tecla("ctrl+s")
            vks = [(e.entrada.tecla.vk, e.entrada.tecla.flags) for e in enviados[0]]
            self.assertEqual(vks, [(0x11, 0), (0x53, 0), (0x53, 2), (0x11, 2)])

    def test_reproducir_doble_clic_derecho_arrastrar_y_tecla(self):
        boton = r.practica().pasos[0].imagen
        escena = np.full((300, 600, 3), 240, dtype=np.uint8)
        h, w = boton.shape[:2]
        escena[60:60+h, 80:80+w] = boton
        rect = (0, 0, 600, 300)
        puntero = [0, 0]

        ses = motor.Sesion(lambda *_: None)
        ses.ventana = MagicMock()
        ses.ventana.capturar.return_value = (escena, rect)
        ses.ventana.verificar.side_effect = lambda r_, p: (r_[0]+p[0], r_[1]+p[1])
        ses.dormir = lambda _: ses.revisar()

        rutina = r.Rutina("Movilidad", [
            r.Paso("Abrir", boton, (w//2, h//2), tipo="doble_clic"),
            r.Paso("Opciones", boton, (w//2, h//2), tipo="clic_derecho"),
            r.Paso("Arrastrar", boton, (w//2, h//2), tipo="arrastrar", destino=(450, 210)),
            r.Paso("Enter", tipo="tecla", tecla="enter"),
        ])

        with patch.object(win, "cursor", lambda: tuple(puntero)), \
                patch.object(win, "mover", lambda p: puntero.__setitem__(slice(None), p)), \
                patch.object(win, "doble_clic") as dc, \
                patch.object(win, "clic_derecho") as cd, \
                patch.object(win, "arrastrar") as ar, \
                patch.object(win, "enviar_tecla") as et:
            ses.reproducir(rutina, automatico=True)
            dc.assert_called_once()
            cd.assert_called_once()
            ar.assert_called_once()
            self.assertEqual(ar.call_args.args[1], (450, 210))
            et.assert_called_once_with("enter")


class InterfazMovilidadYTransformador(unittest.TestCase):
    def test_transformador_arrastre_archivos_y_reorden(self):
        tmp = tempfile.TemporaryDirectory(dir=r.BASE)
        self.addCleanup(tmp.cleanup)
        carpeta = Path(tmp.name)
        jpg = crear_imagen_sintetica(carpeta / "foto_ana.jpg", 1100, 750, "JPEG")

        with patch.object(r, "DATOS", carpeta):
            root = tk.Tk()
            try:
                panel = Panel(root)
                root.update()
                # 1. Arrastrar una imagen al panel principal abre el transformador con la foto cargada.
                panel.recibir_archivos([jpg])
                root.update()
                ctrl = panel.vista_actual()
                self.assertIsInstance(ctrl, TransformadorImagen)
                self.assertIsNotNone(ctrl.ultimo_paso)
                self.assertEqual(ctrl.ultimo_paso.imagen.shape[:2], (500, 500))
                self.assertLessEqual(ctrl.ultimo_peso, r.MAX_BYTES)
                # Cambiar modo y añadir como paso a la rutina.
                ctrl.cambiar_modo(recortes.COMPLETA)
                ctrl.usar()
                root.update()
                self.assertEqual(len(panel.vistas), 1)
                self.assertEqual(panel.rutina.pasos[1].nombre, "foto_ana")
                self.assertEqual(panel.rutina.pasos[1].imagen.shape[:2], (500, 500))

                # 2. Mover paso al final y al inicio (movilidad).
                total = len(panel.rutina.pasos)
                panel.seleccionar(1)
                panel.mover_a(total - 1)
                self.assertEqual(panel.indice, total - 1)
                self.assertEqual(panel.rutina.pasos[-1].nombre, "foto_ana")
                panel.mover_a(0)
                self.assertEqual(panel.indice, 0)
                self.assertEqual(panel.rutina.pasos[0].nombre, "foto_ana")

                # 3. Arrastrar imagen en EditorPaso abre automáticamente el transformador y aplica.
                ed = EditorPaso(panel)
                root.update()
                panel.recibir_archivos([jpg])
                root.update()
                trans = panel.vista_actual()
                self.assertIsInstance(trans, TransformadorImagen)
                trans.usar()
                root.update()
                self.assertIs(panel.vista_actual(), ed)
                ed.cancelar()

                # 4. Invariante de ventana única intacta.
                self.assertEqual(len(panel.vistas), 1)
                self.assertFalse(any(isinstance(w, tk.Toplevel) for w in root.winfo_children()))
            finally:
                panel.soltar.cerrar()
                root.destroy()


if __name__ == "__main__":
    unittest.main()
