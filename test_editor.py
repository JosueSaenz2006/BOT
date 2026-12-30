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

    def test_eliminar_y_nombre_disponible(self):
        self.assertEqual(r.nombre_disponible("Agente · Prueba", ["agente · prueba"]), "Agente · Prueba (2)")
        self.assertEqual(
            r.nombre_disponible("Agente · Prueba", ["Agente · Prueba", "Agente · Prueba (2)"]),
            "Agente · Prueba (3)",
        )
        largo = "Agente · " + "X" * 80
        unico = r.nombre_disponible(largo, [largo[:70]])
        self.assertLessEqual(len(unico), 80)
        self.assertNotEqual(r.clave(unico), r.clave(largo[:70]))

        rutina = r.Rutina("Temporal")
        with self.assertRaises(ValueError):
            rutina.eliminar()
        rutina.guardar()
        archivo = rutina.archivo
        self.assertTrue(archivo.is_file())
        rutina.eliminar()
        self.assertFalse(archivo.exists())
        self.assertFalse((self.datos / "papelera").exists())

        self.assertFalse(r.ejemplo_oculto())
        r.fijar_ejemplo_oculto(True)
        self.assertTrue(r.ejemplo_oculto())
        r.fijar_ejemplo_oculto(False)
        self.assertFalse(r.ejemplo_oculto())

    def test_limite(self):
        with self.assertRaises(ValueError):
            r.Rutina("Demasiados", [r.Paso("Pausa", tipo="pausa")] * 101).guardar()
        self.assertFalse(list(self.datos.glob("*.json")))

    def test_panel_edita_y_elimina_rutinas_agente_duplicadas_y_oculta_ejemplo(self):
        import tkinter as tk
        from interfaz import Panel

        (self.datos / "agente_progreso.json").write_text('{"nivel": 1}\n', encoding="utf-8")
        pasos = [r.Paso("Paso 1", tipo="espera", espera=1.0), r.Paso("Paso 2", tipo="espera", espera=2.0)]
        a1 = r.Rutina("Agente · Misma meta repetida", list(pasos))
        a1.guardar()
        a2 = r.Rutina("Agente · Misma meta repetida", list(pasos))
        a2.guardar()
        copia = r.Rutina("Consulta por RUC · copia", list(pasos))
        copia.guardar()

        root = tk.Tk()
        try:
            panel = Panel(root)
            root.update()
            nombres = [x.nombre for x in panel.rutinas]
            # Sin nombres duplicados al cargar, y agente_progreso.json no cuenta como error.
            self.assertEqual(len(nombres), len({r.clave(n) for n in nombres}))
            self.assertNotIn("No se pudieron cargar", panel.estado_ui.cget("text"))

            # Editar y quitar un paso de cualquiera de las rutinas del agente debe guardar sin error.
            idx_a2 = next(i for i, x in enumerate(panel.rutinas) if x.archivo == a2.archivo)
            panel.elegir(idx_a2)
            borrador = panel.borrador()
            borrador.pasos.pop(1)
            panel.persistir(borrador, 0)
            self.assertEqual(len(r.cargar(a2.archivo).pasos), 1)

            # Eliminar definitivamente una rutina del agente borra su JSON de datos/.
            panel.eliminar_rutina()
            panel._aceptar(None)
            self.assertFalse(a2.archivo.exists())
            self.assertFalse(any(x.archivo == a2.archivo for x in panel.rutinas))

            # Ocultar el ejemplo integrado permite renombrar "Consulta por RUC · copia" a "Consulta por RUC".
            panel.elegir(0)
            self.assertIsNone(panel.rutina.archivo)
            panel.ocultar_ejemplo()
            panel._aceptar(None)
            self.assertTrue(r.ejemplo_oculto())
            self.assertTrue(all(x.archivo is not None for x in panel.rutinas))

            idx_copia = next(i for i, x in enumerate(panel.rutinas) if x.archivo == copia.archivo)
            panel.elegir(idx_copia)
            b_copia = panel.borrador()
            b_copia.nombre = "Consulta por RUC"
            panel.persistir(b_copia, 0)
            self.assertEqual(r.cargar(copia.archivo).nombre, "Consulta por RUC")
        finally:
            panel.soltar.cerrar()
            root.destroy()

    def test_visibilidad_ia_oculta_y_copiar_fases(self):
        import tkinter as tk
        from interfaz import Panel
        from navegacion import GestorRutinas, CopiarFases

        paso_img = r.practica().pasos[0]
        r_orig = r.Rutina("Fase Origen", [
            paso_img,
            r.Paso("Espera 2s", tipo="espera", espera=2.0),
            r.Paso("Pausa manual", tipo="pausa"),
        ], visible_ia=True, oculta=False)
        r_orig.guardar()
        r_dest = r.Rutina("Rutina Destino", [r.Paso("Inicio", tipo="espera", espera=1.0)], visible_ia=False)
        r_dest.guardar()

        # Persistencia de visible_ia y oculta en JSON v2
        rec_dest = r.cargar(r_dest.archivo)
        self.assertFalse(rec_dest.visible_ia)
        self.assertFalse(rec_dest.oculta)

        # Copiar fases (subconjunto y completa) sin mutar origen
        copiados = r.copiar_fases(r_orig, rec_dest, indices=[0, 2])
        self.assertEqual(len(copiados.pasos), 3)
        self.assertEqual(copiados.pasos[1].nombre, paso_img.nombre)
        self.assertEqual(copiados.pasos[2].nombre, "Pausa manual")
        copiados.pasos[1].punto = (1, 1)
        self.assertNotEqual(r_orig.pasos[0].punto, (1, 1))

        root = tk.Tk()
        try:
            panel = Panel(root)
            root.update()
            # rutinas_para_ia excluye las que tienen visible_ia=False
            self.assertNotIn("Rutina Destino", [x.nombre for x in panel.rutinas_para_ia()])
            self.assertIn("Fase Origen", [x.nombre for x in panel.rutinas_para_ia()])

            # GestorRutinas dentro de la misma ventana única
            gestor = GestorRutinas(panel)
            root.update()
            self.assertFalse(any(isinstance(w, tk.Toplevel) for w in root.winfo_children()))
            idx_o = next(i for i, x in enumerate(panel.rutinas) if x.archivo == r_orig.archivo)
            gestor.seleccionar_indice(idx_o)
            gestor.alternar_ia()
            self.assertFalse(r.cargar(r_orig.archivo).visible_ia)
            self.assertNotIn("Fase Origen", [x.nombre for x in panel.rutinas_para_ia()])

            gestor.alternar_oculta()
            self.assertTrue(r.cargar(r_orig.archivo).oculta)
            self.assertNotIn("Fase Origen", list(panel.lista.cget("values")))
            gestor.alternar_oculta()
            self.assertFalse(r.cargar(r_orig.archivo).oculta)
            panel.volver()

            # CopiarFases copia pasos seleccionados de Fase Origen -> Rutina Destino y la deja visible para IA
            cp = CopiarFases(panel, origen=r_orig)
            root.update()
            self.assertFalse(any(isinstance(w, tk.Toplevel) for w in root.winfo_children()))
            cp.elegir_destino_rutina(r_dest)
            cp.seleccionar_todos()
            cp.dejar_ia.set(True)
            cp.aplicar()
            final_dest = r.cargar(r_dest.archivo)
            self.assertEqual(len(final_dest.pasos), 4)
            self.assertTrue(final_dest.visible_ia)
            self.assertIn("Rutina Destino", [x.nombre for x in panel.rutinas_para_ia()])
        finally:
            panel.soltar.cerrar()
            root.destroy()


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

    def test_agente_no_crea_nombres_duplicados(self):
        paso = r.practica().pasos[0]
        s1 = motor.Sesion(lambda *_: None)
        s1._registrar_paso_aprendido("Extrae todos los PDF del RUC 0190345678001", paso)
        s2 = motor.Sesion(lambda *_: None)
        s2._registrar_paso_aprendido("Extrae todos los PDF del RUC 0190345678001", paso)
        self.assertIsNotNone(s1.aprendida)
        self.assertIsNotNone(s2.aprendida)
        self.assertNotEqual(r.clave(s1.aprendida.nombre), r.clave(s2.aprendida.nombre))


if __name__ == "__main__":
    unittest.main()
