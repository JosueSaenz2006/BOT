"""Comprueba la navegación, el retorno de captura y la exclusión entre procesos."""
import subprocess
import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import app
import rutinas
import windows as win
from edicion import EditorPaso, EditorJSON, CrearRutina
from interfaz import Panel


def probar():
    nombre = "Local\\VisionBot.Prueba." + uuid4().hex
    instancia = app.Instancia(nombre)
    assert instancia.principal
    raiz = tk.Tk()
    try:
        with tempfile.TemporaryDirectory(dir=rutinas.BASE) as carpeta, patch.object(
                rutinas, "DATOS", Path(carpeta)):
            panel = Panel(raiz, instancia)
            raiz.update()
            hwnd = win.raiz(raiz.winfo_id())

            def comprobar():
                raiz.update()
                assert win.raiz(raiz.winfo_id()) == hwnd
                assert not any(isinstance(w, tk.Toplevel) for w in raiz.winfo_children())
                assert sum(w.winfo_ismapped() for w in raiz.winfo_children()) == 1
                assert raiz.grab_current() is None

            def esperar(condicion):
                limite = time.monotonic() + 5
                while not condicion():
                    assert time.monotonic() < limite, "No se completó la transición de vista."
                    raiz.update()
                    time.sleep(.02)
                comprobar()

            panel.tab(0)
            with patch.object(panel, "conectar"):
                panel.tab(1)
                comprobar()
                panel.tab(0)

            # La segunda instancia solo notifica a la primera. El borrador se conserva.
            nueva = CrearRutina(panel)
            nueva.nombre.set("Mantener borrador")
            raiz.update()
            raiz.iconify()
            raiz.update()
            subprocess.run([sys.executable, "-B", "-c",
                            "import app,sys; assert not app.Instancia(sys.argv[1]).principal", nombre],
                           cwd=rutinas.BASE, check=True, timeout=15,
                           creationflags=subprocess.CREATE_NO_WINDOW)
            esperar(lambda: raiz.state() == "normal")
            assert nueva.nombre.get() == "Mantener borrador"
            nueva.cancelar()
            comprobar()

            panel.gestionar_rutina()
            comprobar()
            panel.volver()
            panel.renombrar(True)
            comprobar()
            panel.volver()
            panel.iniciar("grabar")
            comprobar()
            panel.volver()
            editor = EditorJSON(panel)
            editor.codigo.delete("1.0", "end")
            editor.codigo.insert("1.0", "{")
            editor.aplicar()
            comprobar()
            panel.volver()
            assert editor.codigo.get("1.0", "end-1c") == "{"
            editor.cancelar()

            for estado in ("normal", "zoomed"):
                raiz.state(estado)
                raiz.update()
                tamano = raiz.geometry()
                paso = EditorPaso(panel)
                paso.nombre.set("Conservar los cambios")
                selector = paso.importar()
                comprobar()
                selector.subir()
                comprobar()
                panel.volver()
                paso.capturar()
                esperar(lambda: panel.sesion is not None and panel.sesion.teclas.listo.is_set())
                assert raiz.state() == "normal" and raiz.winfo_width() < 1000
                panel.cancelar()
                esperar(lambda: panel.sesion is None)
                assert paso.win.winfo_ismapped() and paso.nombre.get() == "Conservar los cambios"
                assert raiz.state() == estado, raiz.state()
                assert raiz.geometry() == tamano, (raiz.geometry(), tamano)
                paso.cancelar()
                comprobar()
            print("Una sola ventana. Activación, borradores, captura, cancelación y tamaño verificados.")
    finally:
        raiz.destroy()
        instancia.cerrar()
    otra = app.Instancia(nombre)
    assert otra.principal
    otra.cerrar()


if __name__ == "__main__":
    probar()
