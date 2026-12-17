"""Prueba de integración con la escena propia de Tk. Nunca mueve el ratón de Windows."""
from contextlib import ExitStack
import tkinter as tk
from queue import Queue
from unittest.mock import patch
import app
import windows as win
import interfaz


def probar(automatico=True):
    root = tk.Tk()
    panel = interfaz.Panel(root)
    panel.auto.set(automatico)
    resultado = []
    errores = []
    punto = [0, 0]
    clics = []
    destino = [None]
    pendientes = Queue()

    def hwnd():
        return destino[0]

    def enviar():
        pendientes.put(tuple(punto))

    def tocar():
        while not pendientes.empty():
            a, b = pendientes.get_nowait()
            tablero = panel.pizarra
            x, y = a-tablero.winfo_rootx(), b-tablero.winfo_rooty()
            clics.append((x, y))
            tablero.event_generate("<Motion>", x=x, y=y)
            tablero.event_generate("<ButtonPress-1>", x=x, y=y)
            tablero.event_generate("<ButtonRelease-1>", x=x, y=y)
        root.after(15, tocar)

    def listo():
        if panel.sesion and panel.sesion.teclas.listo.is_set():
            panel.sesion.teclas.aceptar.set()
        else:
            root.after(40, listo)

    def verificar():
        if panel.sesion:
            if not automatico and "F8 confirma" in panel.indicacion.cget("text"):
                panel.sesion.teclas.aceptar.set()
            if not resultado and panel.guia.cget("text") == "Se recibieron los tres clics.":
                resultado.append("completo")
            root.after(10, verificar)
        else:
            root.after_idle(comprobar_retorno)

    def comprobar_retorno():
        root.update_idletasks()
        if len(panel.vistas) != 1 or not panel.principal.winfo_ismapped():
            errores.append(("No volvió al panel principal", len(panel.vistas), root.state()))
        root.destroy()

    def iniciar():
        destino[0] = win.raiz(root.winfo_id())
        panel.practicar()
        assert win.raiz(panel.demo.winfo_id()) == destino[0]
        tocar()
        root.after(750, listo)
        root.after(100, verificar)

    with ExitStack() as stack:
        for nombre, valor in {
            "activa": hwnd, "sobre": lambda *_: hwnd(), "cursor": lambda: tuple(punto),
            "mover": lambda par: punto.__setitem__(slice(None), par), "clic": enviar
        }.items():
            stack.enter_context(patch.object(win, nombre, valor))
        stack.enter_context(patch.object(panel, "informar", lambda *a, **_: errores.append(a)))
        root.after(250, iniciar)
        root.after(25000, root.destroy)
        root.mainloop()
    if errores or len(clics) != 3 or not resultado:
        raise AssertionError((errores, clics, resultado))
    print("Tres botones reconocidos y activados dentro de la ventana de prueba.", clics)


if __name__ == "__main__":
    probar()
