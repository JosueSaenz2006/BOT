"""Prueba nativa de edición. Solo usa controles de la propia app y datos temporales."""
from pathlib import Path
import tempfile
import tkinter as tk
from unittest.mock import patch

import app
from edicion import CrearRutina, EditorPaso, EditorJSON
from interfaz import Panel
import rutinas as r


def probar():
    with tempfile.TemporaryDirectory(dir=r.BASE) as carpeta, patch.object(r, "DATOS", Path(carpeta)):
        root = tk.Tk()
        try:
            panel = Panel(root)
            root.update()
            crear = CrearRutina(panel)
            crear.ejemplo()
            crear.agregar_texto("Investigar")
            crear.aplicar()
            root.update()
            assert [p.tipo for p in panel.rutina.pasos] == ["clic", "clic", "clic", "aprender"]
            panel.duplicar()
            panel.mover(1)
            assert panel.indice == 2
            with patch("interfaz.messagebox.askyesno", return_value=True):
                panel.quitar()
            panel.seleccionar(0)
            editor = EditorPaso(panel)
            root.update()
            x, y, ancho, alto, _, _ = editor.lienzo.mapa
            editor.lienzo.event_generate("<Button-1>", x=x+ancho//2, y=y+alto//2)
            editor.segundos.set("1,25")
            editor.aplicar()
            p = panel.rutina.pasos[0]
            assert p.punto == (57, 18) and p.espera == 1.25, (p.punto, p.espera)
            otro = EditorPaso(panel, nuevo=True)
            otro.nombre.set("Pausa para revisar")
            otro.accion.set(r.TIPOS["pausa"])
            otro.cambiar()
            otro.aplicar()
            assert panel.rutina.pasos[1].tipo == "pausa"
            ventana = EditorJSON(panel)
            nuevo = ventana.codigo.get("1.0", "end-1c").replace("Pausa para revisar", "Comprobar")
            ventana.codigo.delete("1.0", "end")
            ventana.codigo.insert("1.0", nuevo)
            ventana.aplicar()
            archivo = panel.rutina.archivo
            assert r.cargar(archivo).pasos[1].nombre == "Comprobar"
            panel.elegir(0)
            panel.duplicar()
            assert len(panel.rutina.pasos) == 11 and len(panel.rutinas[0].pasos) == 10
            dialogo = CrearRutina(panel)
            with patch("edicion.filedialog.askopenfilenames", return_value=[
                    str(r.RECURSOS/"consultar.png"), str(r.RECURSOS/"continuar.png")]):
                dialogo.importar()
            assert len(dialogo.pasos()) == 2 and dialogo.pasos()[0].imagen is not None
            dialogo.cancelar()
            panel.rutina.objetivo = "Objetivo guardado"
            panel.rutina.pasos = r.practica().pasos
            panel.meta.insert("1.0", "objetivo guardado")
            with patch.object(panel, "iniciar") as iniciar, patch.object(panel, "conectar") as conectar:
                panel.pedir()
                assert iniciar.call_args.args[0] == "memoria"
                conectar.assert_not_called()
            print("Editor verificado: lista, edición, coordenadas, orden, copia, JSON, PNG y memoria.")
        finally:
            root.destroy()


if __name__ == "__main__":
    probar()
