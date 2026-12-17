"""Win32. Captura del cliente seleccionado, atajos temporales y envío de entrada."""
import ctypes as c
from ctypes import wintypes as w
import os
from queue import Queue
import threading
import time

import numpy as np

u = c.WinDLL("user32", use_last_error=True)
g = c.WinDLL("gdi32", use_last_error=True)
PTR = c.c_void_p
LONG_PTR = c.c_ssize_t
HOOK = c.WINFUNCTYPE(LONG_PTR, c.c_int, w.WPARAM, w.LPARAM)


def firma(lib, nombre, salida, *tipos):
    f = getattr(lib, nombre)
    f.restype = salida
    f.argtypes = tipos
    return f


firma(u, "GetForegroundWindow", w.HWND)
firma(u, "GetAncestor", w.HWND, w.HWND, w.UINT)
firma(u, "WindowFromPoint", w.HWND, w.POINT)
firma(u, "GetWindowThreadProcessId", w.DWORD, w.HWND, PTR)
firma(u, "GetClientRect", w.BOOL, w.HWND, PTR)
firma(u, "ClientToScreen", w.BOOL, w.HWND, PTR)
firma(u, "GetDC", w.HDC, w.HWND)
firma(u, "ReleaseDC", c.c_int, w.HWND, w.HDC)
firma(u, "PrintWindow", w.BOOL, w.HWND, w.HDC, w.UINT)
firma(g, "CreateCompatibleDC", w.HDC, w.HDC)
firma(g, "CreateDIBSection", PTR, w.HDC, PTR, w.UINT, PTR, PTR, w.DWORD)
firma(g, "SelectObject", PTR, w.HDC, PTR)
firma(g, "DeleteObject", w.BOOL, PTR)
firma(g, "DeleteDC", w.BOOL, w.HDC)
firma(u, "SetWindowsHookExW", PTR, c.c_int, HOOK, PTR, w.DWORD)
firma(u, "CallNextHookEx", LONG_PTR, PTR, c.c_int, w.WPARAM, w.LPARAM)
firma(u, "UnhookWindowsHookEx", w.BOOL, PTR)
firma(u, "SendInput", w.UINT, w.UINT, PTR, c.c_int)
firma(u, "GetWindowRect", w.BOOL, w.HWND, PTR)
firma(u, "SetWindowPos", w.BOOL, w.HWND, w.HWND, c.c_int, c.c_int, c.c_int, c.c_int, w.UINT)


def dpi():
    if not u.SetProcessDpiAwarenessContext(PTR(-4)):
        u.SetThreadDpiAwarenessContext(PTR(-4))


def raiz(hwnd):
    return u.GetAncestor(hwnd, 2)


def proceso(hwnd):
    pid = w.DWORD()
    u.GetWindowThreadProcessId(hwnd, c.byref(pid))
    return pid.value


def activa():
    return u.GetForegroundWindow()


def cursor():
    pt = w.POINT()
    if not u.GetCursorPos(c.byref(pt)):
        raise OSError("No hay un escritorio interactivo disponible.")
    return pt.x, pt.y


def sobre(x, y):
    return raiz(u.WindowFromPoint(w.POINT(x, y)))


def posicion(hwnd):
    rect, pt = w.RECT(), w.POINT()
    if not u.GetClientRect(hwnd, c.byref(rect)) or not u.ClientToScreen(hwnd, c.byref(pt)):
        raise RuntimeError("La ventana se cerró.")
    return pt.x, pt.y, rect.right, rect.bottom


def apartar(root, x, y):
    """Mover la ventana compacta si tapa el objetivo sin quitar el foco al destino."""
    hwnd = raiz(root.winfo_id())
    rect = w.RECT()
    if not u.GetWindowRect(hwnd, c.byref(rect)):
        return
    if rect.left-24 <= x < rect.right+24 and rect.top-24 <= y < rect.bottom+24:
        alto = root.winfo_screenheight()
        arriba = 12 if y > alto//2 else alto - (rect.bottom-rect.top) - 85
        u.SetWindowPos(hwnd, None, 12, max(0, arriba), 0, 0, 0x15)


class Ventana:
    def __init__(self, hwnd, practica=None):
        self.hwnd = hwnd
        self.pid = proceso(hwnd)
        if not self.pid or (self.pid == os.getpid() and hwnd != practica):
            raise RuntimeError("Elige otra ventana para iniciar.")
        self.comprobar()

    def comprobar(self):
        if (activa() != self.hwnd or proceso(self.hwnd) != self.pid
                or u.IsIconic(self.hwnd) or not u.IsWindowVisible(self.hwnd)):
            raise RuntimeError("Cambió la ventana activa. Se devolvió el control.")
        return posicion(self.hwnd)

    def capturar(self):
        # PW_CLIENTONLY | PW_RENDERFULLCONTENT. Sin leer el escritorio completo.
        rect = self.comprobar()
        x, y, ancho, alto = rect
        if min(ancho, alto) < 50 or ancho * alto > 25_000_000:
            raise RuntimeError("Ajusta el tamaño de la ventana.")
        info = (c.c_int32 * 10)(40, ancho, -alto, 1 | (32 << 16))
        bits = PTR()
        dc = u.GetDC(self.hwnd)
        mem = g.CreateCompatibleDC(dc)
        bmp = g.CreateDIBSection(dc, c.byref(info), 0, c.byref(bits), None, 0)
        prev = g.SelectObject(mem, bmp) if bmp and mem else None
        try:
            if not prev or not u.PrintWindow(self.hwnd, mem, 3):
                raise RuntimeError("Windows no permitió capturar la ventana.")
            g.GdiFlush()
            raw = (c.c_ubyte * (ancho * alto * 4)).from_address(bits.value)
            frame = np.ctypeslib.as_array(raw).reshape(alto, ancho, 4)[:, :, :3].copy()
        finally:
            if prev:
                g.SelectObject(mem, prev)
            if bmp:
                g.DeleteObject(bmp)
            if mem:
                g.DeleteDC(mem)
            if dc:
                u.ReleaseDC(self.hwnd, dc)
        if self.comprobar() != rect:
            raise RuntimeError("La ventana se movió durante la captura.")
        if frame[::6, ::6].max() < 5:
            raise RuntimeError("Captura negra. Comprueba que la app permite capturar su contenido.")
        return frame, rect

    def verificar(self, rect, punto):
        if self.comprobar() != rect:
            raise RuntimeError("La ventana cambió de posición.")
        x, y, ancho, alto = rect
        px, py = punto
        if not (0 <= px < ancho and 0 <= py < alto) or sobre(x+px, y+py) != self.hwnd:
            raise RuntimeError("El control está tapado o fuera de la ventana.")
        return x+px, y+py


class Mouse(c.Structure):
    _fields_ = [("dx", w.LONG), ("dy", w.LONG), ("data", w.DWORD), ("flags", w.DWORD),
                ("time", w.DWORD), ("extra", c.c_size_t)]


class Tecla(c.Structure):
    _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD),
                ("time", w.DWORD), ("extra", c.c_size_t)]


class Entrada(c.Union):
    _fields_ = [("mouse", Mouse), ("tecla", Tecla)]


class Input(c.Structure):
    _fields_ = [("tipo", w.DWORD), ("entrada", Entrada)]


def enviar(eventos):
    for vk in (1, 2, 4, 16, 17, 18, 91, 92):
        if u.GetAsyncKeyState(vk) & 0x8000:
            raise RuntimeError("Suelta los botones y las teclas modificadoras antes de ejecutar.")
    n = len(eventos)
    if u.SendInput(n, (Input * n)(*eventos), c.sizeof(Input)) != n:
        raise RuntimeError("Windows bloqueó la entrada. Revisa los permisos de la ventana.")


def mover(punto):
    if not u.SetCursorPos(*punto) or cursor() != punto:
        raise RuntimeError("No se pudo situar el puntero.")


def clic():
    enviar([Input(0, Entrada(mouse=Mouse(flags=flag))) for flag in (2, 4)])


def escribir_ruc(ruc):
    if not (ruc.isascii() and ruc.isdigit() and len(ruc) == 13):
        raise ValueError("Introduce un RUC de 13 dígitos.")
    escribir_texto(ruc)


def escribir_texto(texto):
    if not texto.strip() or len(texto) > 200 or not texto.isprintable():
        raise ValueError("Solo se admite texto de una línea, hasta 200 caracteres.")
    enviar_unicode(texto)


def enviar_unicode(texto):
    unidades = memoryview(texto.encode("utf-16-le")).cast("H")
    enviar([Input(1, Entrada(tecla=Tecla(scan=unidad, flags=f))) for unidad in unidades for f in (4, 6)])


def control_v():
    eventos = ((0x11, 0), (0x56, 0), (0x56, 2), (0x11, 2))
    enviar([Input(1, Entrada(tecla=Tecla(vk=vk, flags=flags))) for vk, flags in eventos])


class Controles:
    """Escucha solo durante una sesión. No intercepta texto ni suprime clics físicos."""
    def __init__(self):
        self.fin = threading.Event()
        self.guardar = threading.Event()
        self.listo = threading.Event()
        self.aceptar = threading.Event()
        self.corregir = threading.Event()
        self.clics = Queue()
        self.grabando = False
        self.vigilando = False
        self.error = ""
        self.hilo = threading.Thread(target=self._escuchar, daemon=True)

    def __enter__(self):
        self.hilo.start()
        if not self.listo.wait(3) or self.error:
            self.cerrar()
            raise RuntimeError(self.error or "No se pudieron activar los atajos.")
        return self

    def cerrar(self):
        self.fin.set()
        if self.hilo.is_alive():
            u.PostThreadMessageW(self.hilo.native_id, 0x12, 0, 0)
            self.hilo.join(1)

    def __exit__(self, *_):
        self.cerrar()

    def _escuchar(self):
        @HOOK
        def evento(n, wp, lp):
            if n >= 0 and wp in (0x201, 0x204, 0x207, 0x20A):
                # MSLLHOOKSTRUCT comienza con POINT, mouseData y flags.
                pos = w.POINT.from_address(lp)
                flags = w.DWORD.from_address(lp + 12).value
                if not flags & 1:
                    if self.vigilando:
                        self.fin.set()
                    if self.grabando and wp == 0x201:
                        self.clics.put((time.monotonic(), pos.x, pos.y, activa(), sobre(pos.x, pos.y)))
            return u.CallNextHookEx(None, n, wp, lp)

        hook = None
        atajos = []
        try:
            for key in (7, 8, 9, 10):
                if not u.RegisterHotKey(None, key, 0x4000, 0x6F + key):
                    self.error = f"F{key} está ocupado. Libera el atajo y vuelve a intentar."
                    return
                atajos.append(key)
            hook = u.SetWindowsHookExW(14, evento, None, 0)
            if not hook:
                self.error = "Windows no pudo activar el control del ratón."
                return
            self.listo.set()
            msg = w.MSG()
            while u.GetMessageW(c.byref(msg), None, 0, 0) > 0:
                if msg.message == 0x312:
                    {7: self.corregir, 8: self.aceptar, 9: self.guardar, 10: self.fin}[msg.wParam].set()
                else:
                    u.TranslateMessage(c.byref(msg))
                    u.DispatchMessageW(c.byref(msg))
        finally:
            self.fin.set()
            if hook:
                u.UnhookWindowsHookEx(hook)
            for key in atajos:
                u.UnregisterHotKey(None, key)
            self.listo.set()
