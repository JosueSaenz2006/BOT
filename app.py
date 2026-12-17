"""Una instancia visible por sesión de Windows."""
import ctypes as c
from ctypes import wintypes as w
import sys

if sys.platform != "win32":
    raise SystemExit("Vision Bot requiere Windows.")


class Instancia:
    """El primer proceso conserva el evento. Los siguientes solo piden activación."""
    def __init__(self, nombre=r"Local\VisionBot.Escritorio"):
        self.k = k = c.WinDLL("kernel32", use_last_error=True)
        k.CreateEventW.argtypes = (c.c_void_p, w.BOOL, w.BOOL, w.LPCWSTR)
        k.CreateEventW.restype = w.HANDLE
        k.SetEvent.argtypes = (w.HANDLE,)
        k.WaitForSingleObject.argtypes = (w.HANDLE, w.DWORD)
        k.CloseHandle.argtypes = (w.HANDLE,)
        c.set_last_error(0)
        self.evento = k.CreateEventW(None, False, False, nombre)
        error = c.get_last_error()
        if not self.evento:
            raise c.WinError(error)
        self.principal = error != 183  # ERROR_ALREADY_EXISTS
        if not self.principal:
            k.SetEvent(self.evento)
            self.cerrar()

    def activar(self):
        return self.evento is not None and self.k.WaitForSingleObject(self.evento, 0) == 0

    def cerrar(self):
        if self.evento is not None:
            self.k.CloseHandle(self.evento)
            self.evento = None


if __name__ == "__main__":
    instancia = Instancia()
    if not instancia.principal:
        raise SystemExit(0)

if __name__ == "__main__":
    import tkinter as tk
    try:
        try:
            import windows
            windows.dpi()
            from interfaz import Panel
        except ImportError:
            root = tk.Tk()
            root.title("Vision Bot")
            tk.Label(root, text="Faltan dependencias. Ejecuta Instalar.cmd y vuelve a abrir Vision Bot.",
                     padx=30, pady=30).pack()
        else:
            root = tk.Tk()
            Panel(root, instancia=instancia)
        root.mainloop()
    finally:
        instancia.cerrar()
else:
    import windows
    windows.dpi()
