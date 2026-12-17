"""Aprendizaje por demostración y JSON. Todas las entradas al escritorio se simulan."""
import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock

import app
import asistente
import motor
import rutinas as r
import vision
import windows as win
import cv2 as cv
import numpy as np


def escena(x=140, y=80):
    img = np.full((250, 600, 3), 240, np.uint8)
    boton = r.practica().pasos[0].imagen
    h, w = boton.shape[:2]
    img[y:y+h, x:x+w] = boton
    return img


class Datos(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory(dir=r.BASE)
        self.addCleanup(carpeta.cleanup)
        self.datos = Path(carpeta.name)
        self.enterContext(patch.object(r, "DATOS", self.datos))

    def test_json_visual_y_ventana(self):
        rutina = r.practica()
        rutina.pasos[0].posicion = (220, 73)
        rutina.pasos[0].nombre = "Ejemplo [1,2]"
        rutina.pasos.extend([r.Paso("Clic fijo", tipo="punto", posicion=(5, 12)),
                             r.Paso("Carga", tipo="espera", espera=1.2),
                             r.Paso("Por conocer", tipo="aprender")])
        rutina.guardar()
        datos = json.loads(rutina.archivo.read_text(encoding="utf-8"))
        self.assertEqual(datos["version"], 2)
        self.assertNotIn("png", datos["pasos"][0])
        self.assertTrue((self.datos / datos["pasos"][0]["imagen"]).is_file())
        datos["pasos"][0]["punto"] = [8, 9]
        datos["pasos"][0]["espera"] = .4
        rutina.archivo.write_text(json.dumps(datos), encoding="utf-8")
        otra = r.cargar(rutina.archivo)
        self.assertEqual(otra.pasos[0].nombre, "Ejemplo [1,2]")
        self.assertEqual(otra.pasos[0].punto, (8, 9))
        self.assertEqual(otra.pasos[0].espera, .4)
        self.assertEqual(otra.pasos[0].posicion, (220, 73))
        self.assertEqual(otra.pasos[3].posicion, (5, 12))
        self.assertEqual(otra.pasos[5].tipo, "aprender")
        np.testing.assert_array_equal(otra.pasos[0].imagen, rutina.pasos[0].imagen)

    def test_compatibilidad(self):
        p = r.practica().pasos[0]
        raw = base64.b64encode(cv.imencode(".png", p.imagen)[1]).decode("ascii")
        archivo = self.datos / "anterior.json"
        anterior = {"version":1, "nombre":"Anterior", "pasos":[
            {"tipo":"clic", "nombre":"Consultar", "punto":p.punto, "espera":.9, "png":raw}]}
        archivo.write_text(json.dumps(anterior), encoding="utf-8")
        rutina = r.cargar(archivo)
        self.assertEqual(rutina.pasos[0].punto, p.punto)
        self.assertEqual(json.loads(archivo.read_text())["version"], 1)
        rutina.guardar()
        self.assertEqual(json.loads(archivo.read_text(encoding="utf-8"))["version"], 2)

    def test_invalido_no_pisa_archivo(self):
        rutina = r.practica()
        rutina.guardar()
        antes = rutina.archivo.read_bytes()
        for cambios in ({"imagen":"../recursos/visor.png"}, {"punto":[-1,2]}, {"punto":[1,2,3]},
                        {"punto":[1.2,9]}, {"espera":32}, {"tipo":"shell"}, {"punto":[500,1]}):
            datos = json.loads(antes)
            datos["pasos"][0].update(cambios)
            with self.assertRaises(ValueError):
                r.desde_texto(json.dumps(datos), rutina.archivo).guardar()
        self.assertEqual(antes, rutina.archivo.read_bytes())

    def test_secuencia_y_copia(self):
        biblioteca = r.catalogo([r.consulta()])
        pasos = r.secuencia("Consultar, IMPRIMIR CERTIFICADO → Continuar\nBuscar ficha", biblioteca)
        self.assertEqual([p.tipo for p in pasos], ["clic", "clic", "clic", "aprender"])
        pasos[0].punto = (1, 1)
        self.assertNotEqual(biblioteca["consultar"].punto, (1, 1))
        confusa = r.catalogo([r.consulta(), r.Rutina("otro", pasos)])
        self.assertEqual(r.secuencia("Consultar", confusa)[0].tipo, "aprender")

    def test_archivar(self):
        rutina = r.Rutina("Vacía")
        rutina.guardar()
        rutina.archivar()
        self.assertFalse(rutina.archivo.exists())
        self.assertEqual(len(list((self.datos / "papelera").glob("*.json"))), 1)

    def test_limite(self):
        with self.assertRaises(ValueError):
            r.Rutina("Demasiados", [r.Paso("Pausa", tipo="pausa")] * 101).guardar()
        self.assertFalse(list(self.datos.glob("*.json")))


class Aprendizaje(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=r.BASE)
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.object(r, "DATOS", Path(temp.name)))
        self.img = escena()
        self.rect = (30, 40, 600, 250)
        self.puntero = (30+195,40+98)
        self.s = motor.Sesion(lambda *_: None)
        self.s.ventana = MagicMock()
        self.s.ventana.capturar.return_value = (self.img, self.rect)
        self.s.dormir = lambda _:self.s.revisar()
        self.enterContext(patch.object(win, "cursor", lambda:self.puntero))
        self.enterContext(patch.object(win, "mover", lambda p:setattr(self, "puntero", p)))
        self.click = self.enterContext(patch.object(win, "clic"))

    def test_ensenar_y_repetir_en_otro_lugar(self):
        original = r.Rutina("Aprende", [r.Paso("Mi botón", tipo="aprender")])
        original.guardar()
        self.s.confirmar = MagicMock(return_value=False)
        self.s.reproducir(original, automatico=True)
        self.assertEqual(self.s.confirmar.call_count, 2)
        reabierta = r.cargar(original.archivo)
        p = reabierta.pasos[0]
        self.assertEqual(p.tipo, "clic")
        self.assertEqual(p.posicion, (195, 98))
        self.s.ventana.capturar.return_value = (escena(220, 96), self.rect)
        self.s.reproducir(reabierta, automatico=True)
        self.assertEqual(self.s.confirmar.call_count, 2)
        self.assertEqual(self.puntero, (30+275,40+114))
        self.assertEqual(self.click.call_count, 2)

    def test_punto_fijo_siempre_confirmado(self):
        r1 = r.Rutina("Fija", [r.Paso("Aquí", tipo="punto", posicion=(42, 76))])
        self.s.confirmar = MagicMock(return_value=False)
        self.s.reproducir(r1, automatico=True)
        self.s.confirmar.assert_called_once()
        self.assertEqual(self.puntero, (72, 116))
        r1.pasos[0].posicion = (699, 500)
        with self.assertRaises(ValueError):
            self.s.reproducir(r1, automatico=True)
        self.click.assert_called_once()

    def test_memoria_y_correccion(self):
        propuesta = asistente.Propuesta("clic", (180, 87), "Consultar")
        self.s.consultar = MagicMock(return_value=propuesta)
        self.s.confirmar = MagicMock(side_effect=[True,False])
        self.s.guiar("Mi objetivo", "modelo de prueba", 1, aprender=True)
        self.assertEqual(self.puntero, (225, 138))
        recargada = r.cargar(self.s.aprendida.archivo)
        self.assertIs(r.recordar("  MI OBJETIVO  ", [recargada]), recargada)
        self.assertIsNone(r.recordar("Otra tarea", [recargada]))
        self.assertEqual(recargada.pasos[0].posicion, (195, 98))
        self.s.confirmar = MagicMock(return_value=False)
        self.s.reproducir(recargada)
        self.s.consultar.assert_called_once()
        self.assertEqual(self.click.call_count, 2)

    def test_sin_permiso_no_aprende(self):
        self.s.consultar = MagicMock(return_value=asistente.Propuesta("clic", (180, 87), "Consultar"))
        self.s.confirmar = MagicMock(return_value=False)
        self.s.guiar("Prueba", "modelo de prueba", 1)
        self.assertIsNone(self.s.aprendida)
        self.assertFalse(list(r.DATOS.iterdir()))

    def test_cancelacion_no_aprende(self):
        self.s.confirmar = MagicMock(side_effect=[False, motor.Detenido()])
        with self.assertRaises(motor.Detenido):
            self.s.reproducir(r.Rutina("Aprende", [r.Paso("Botón", tipo="aprender")]))
        self.click.assert_not_called()
        self.assertIsNone(self.s.aprendida)
        self.assertFalse(list(r.DATOS.iterdir()))

    def test_espera_temporizada(self):
        self.s.dormir = MagicMock()
        self.s.reproducir(r.Rutina("Esperar", [r.Paso("Carga", tipo="espera", espera=2.7)]))
        self.s.dormir.assert_called_once_with(2.7)
        self.click.assert_not_called()

    def test_texto_manual_incluso_en_automatico(self):
        paso = r.practica().pasos[0]
        paso.tipo = "texto"
        paso.texto = "Prueba única"
        paso.escritura = "teclear"
        rutina = r.Rutina("Texto", [paso])
        rutina.guardar()
        self.s.confirmar = MagicMock(return_value=False)
        with patch.object(win, "enviar") as enviar:
            self.s.reproducir(r.cargar(rutina.archivo), automatico=True)
            self.s.confirmar.assert_called_once()
            self.assertEqual(enviar.call_count, len(paso.texto))
            self.assertEqual(sum(len(c.args[0]) for c in enviar.call_args_list), 2*len(paso.texto))
            self.assertNotIn(r.clave(paso.nombre), r.catalogo([rutina]))

    def test_rechazar_atajos_en_texto(self):
        with self.assertRaises(ValueError), patch.object(win, "enviar"):
            win.escribir_texto("abc\n")


if __name__ == "__main__":
    unittest.main()
