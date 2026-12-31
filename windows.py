"""Win32. Captura de ventana o escritorio, atajos temporales, entrada y arrastre de archivos."""
import ctypes as c
from ctypes import wintypes as w
import os
from pathlib import Path
from queue import Queue
import threading
import time

import numpy as np

u = c.WinDLL("user32", use_last_error=True)
g = c.WinDLL("gdi32", use_last_error=True)
sh = c.WinDLL("shell32", use_last_error=True)
cc = c.WinDLL("comctl32", use_last_error=True)
PTR = c.c_void_p
LONG_PTR = c.c_ssize_t
HOOK = c.WINFUNCTYPE(LONG_PTR, c.c_int, w.WPARAM, w.LPARAM)
WNDENUMPROC = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
SUBCLASS = c.WINFUNCTYPE(LONG_PTR, w.HWND, w.UINT, w.WPARAM, w.LPARAM, c.c_size_t, c.c_size_t)


def firma(lib, nombre, salida, *tipos):
    f = getattr(lib, nombre)
    f.restype = salida
    f.argtypes = tipos
    return f


firma(u, "GetForegroundWindow", w.HWND)
firma(u, "GetAncestor", w.HWND, w.HWND, w.UINT)
firma(u, "GetWindow", w.HWND, w.HWND, w.UINT)
firma(u, "GetClassNameW", c.c_int, w.HWND, w.LPWSTR, c.c_int)
firma(u, "GetWindowTextW", c.c_int, w.HWND, w.LPWSTR, c.c_int)
firma(u, "EnumChildWindows", w.BOOL, w.HWND, WNDENUMPROC, w.LPARAM)
firma(u, "WindowFromPoint", w.HWND, w.POINT)
firma(u, "GetWindowThreadProcessId", w.DWORD, w.HWND, PTR)
firma(u, "GetClientRect", w.BOOL, w.HWND, PTR)
firma(u, "ClientToScreen", w.BOOL, w.HWND, PTR)
firma(u, "GetDC", w.HDC, w.HWND)
firma(u, "ReleaseDC", c.c_int, w.HWND, w.HDC)
firma(u, "PrintWindow", w.BOOL, w.HWND, w.HDC, w.UINT)
firma(g, "BitBlt", w.BOOL, w.HDC, c.c_int, c.c_int, c.c_int, c.c_int, w.HDC, c.c_int, c.c_int, w.DWORD)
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
firma(u, "GetSystemMetrics", c.c_int, c.c_int)
firma(u, "MonitorFromPoint", PTR, w.POINT, w.DWORD)
firma(u, "GetMonitorInfoW", w.BOOL, PTR, PTR)
firma(u, "ChangeWindowMessageFilterEx", w.BOOL, w.HWND, w.UINT, w.DWORD, PTR)
firma(sh, "DragAcceptFiles", None, w.HWND, w.BOOL)
firma(sh, "DragQueryFileW", w.UINT, PTR, w.UINT, w.LPWSTR, w.UINT)
firma(sh, "DragFinish", None, PTR)
firma(cc, "SetWindowSubclass", w.BOOL, w.HWND, SUBCLASS, c.c_size_t, c.c_size_t)
firma(cc, "RemoveWindowSubclass", w.BOOL, w.HWND, SUBCLASS, c.c_size_t)
firma(cc, "DefSubclassProc", LONG_PTR, w.HWND, w.UINT, w.WPARAM, w.LPARAM)


class MonitorInfo(c.Structure):
    _fields_ = [("cbSize", w.DWORD), ("rcMonitor", w.RECT), ("rcWork", w.RECT), ("dwFlags", w.DWORD)]


def dpi():
    if not u.SetProcessDpiAwarenessContext(PTR(-4)):
        u.SetThreadDpiAwarenessContext(PTR(-4))


def raiz(hwnd):
    return u.GetAncestor(hwnd, 2)


def dueno(hwnd):
    return u.GetWindow(hwnd, 4) or u.GetAncestor(hwnd, 3)


def clase(hwnd):
    if not hwnd:
        return ""
    buf = c.create_unicode_buffer(128)
    n = u.GetClassNameW(hwnd, buf, 128)
    return buf.value[:n] if n else ""


def titulo_ventana(hwnd):
    if not hwnd:
        return ""
    buf = c.create_unicode_buffer(256)
    n = u.GetWindowTextW(hwnd, buf, 256)
    return buf.value[:n] if n else ""


def buscar_campo_nombre_dialogo(hwnd_dlg):
    """Localiza el cuadro Edit 'Nombre de archivo / File name' en la mitad inferior de un #32770."""
    dlg_rect = rect_ventana(hwnd_dlg)
    if not dlg_rect:
        return None
    dl, dt, dr, db = dlg_rect
    umbral_y = dt + (db - dt) * 0.50
    candidatos = []

    @WNDENUMPROC
    def visitar(ch, _):
        if u.IsWindowVisible(ch) and clase(ch).lower() == "edit":
            r_ch = rect_ventana(ch)
            if r_ch:
                l, t, r_, b = r_ch
                ancho = r_ - l
                alto = b - t
                cy = (t + b) / 2
                if cy >= umbral_y and ancho >= 80 and alto >= 12:
                    candidatos.append((t, -ancho, (l + r_) // 2, (t + b) // 2))
        return True

    u.EnumChildWindows(hwnd_dlg, visitar, 0)
    if not candidatos:
        return None
    candidatos.sort()
    _, _, cx, cy = candidatos[0]
    return cx, cy


def dialogo_guardar_activo():
    """Devuelve (hwnd, titulo) si la ventana activa es un diálogo nativo #32770 de Guardar/Abrir."""
    fg = activa()
    if not fg or not u.IsWindowVisible(fg):
        return None
    if clase(fg).lower() != "#32770":
        return None
    if buscar_campo_nombre_dialogo(fg) is None:
        return None
    return fg, titulo_ventana(fg)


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


def pertenece(hwnd, base, pid):
    if not hwnd:
        return False
    if hwnd == base:
        return True
    if proceso(hwnd) == os.getpid():
        return False
    if u.GetWindow(hwnd, 4) == base or u.GetAncestor(hwnd, 3) == base:
        return True
    nombre = clase(hwnd).lower()
    if nombre in ("tooltips_class32", "#32768"):
        return True
    return proceso(hwnd) == pid and nombre in ("#32770", "chrome_widgetwin_1", "chrome_widgetwin_2")


def posicion(hwnd):
    rect, pt = w.RECT(), w.POINT()
    if not u.GetClientRect(hwnd, c.byref(rect)) or not u.ClientToScreen(hwnd, c.byref(pt)):
        raise RuntimeError("La ventana se cerró.")
    return pt.x, pt.y, rect.right, rect.bottom


def rect_ventana(hwnd):
    rect = w.RECT()
    if not hwnd or not u.GetWindowRect(hwnd, c.byref(rect)):
        return None
    return rect.left, rect.top, rect.right, rect.bottom


def rect_cliente_ventana(hwnd=None):
    """Devuelve (x, y, ancho, alto) del área cliente de la ventana activa ajena a Vision Bot."""
    objetivo = hwnd or activa()
    if not objetivo or proceso(objetivo) == os.getpid():
        return None
    if not u.IsWindowVisible(objetivo) or u.IsIconic(objetivo):
        return None
    try:
        x, y, ancho, alto = posicion(objetivo)
    except RuntimeError:
        return None
    if min(ancho, alto) < 100:
        return None
    return x, y, ancho, alto


def pantalla_virtual():
    x, y = u.GetSystemMetrics(76), u.GetSystemMetrics(77)
    ancho, alto = u.GetSystemMetrics(78), u.GetSystemMetrics(79)
    if ancho <= 0 or alto <= 0:
        return 0, 0, max(1, u.GetSystemMetrics(0)), max(1, u.GetSystemMetrics(1))
    return x, y, ancho, alto


def capturar_pantalla_rect(x, y, ancho, alto):
    if min(ancho, alto) < 10 or ancho * alto > 40_000_000:
        raise RuntimeError("Ajusta el tamaño del área de captura.")
    info = (c.c_int32 * 10)(40, ancho, -alto, 1 | (32 << 16))
    bits = PTR()
    dc = u.GetDC(None)
    mem = g.CreateCompatibleDC(dc)
    bmp = g.CreateDIBSection(dc, c.byref(info), 0, c.byref(bits), None, 0)
    prev = g.SelectObject(mem, bmp) if bmp and mem else None
    try:
        # SRCCOPY | CAPTUREBLT captura también diálogos, menús y capas compuestas.
        if not prev or not g.BitBlt(mem, 0, 0, ancho, alto, dc, x, y, 0x40CC0020):
            raise RuntimeError("Windows no permitió capturar la pantalla.")
        g.GdiFlush()
        raw = (c.c_ubyte * (ancho * alto * 4)).from_address(bits.value)
        return np.ctypeslib.as_array(raw).reshape(alto, ancho, 4)[:, :, :3].copy()
    finally:
        if prev:
            g.SelectObject(mem, prev)
        if bmp:
            g.DeleteObject(bmp)
        if mem:
            g.DeleteDC(mem)
        if dc:
            u.ReleaseDC(None, dc)


def apartar(root, x, y):
    """Mover la ventana compacta si tapa el objetivo sin quitar el foco al destino."""
    hwnd = raiz(root.winfo_id())
    rect = w.RECT()
    if not u.GetWindowRect(hwnd, c.byref(rect)):
        return
    if rect.left-28 <= x < rect.right+28 and rect.top-28 <= y < rect.bottom+28:
        mw = rect.right - rect.left
        mh = rect.bottom - rect.top
        mi = MonitorInfo(cbSize=c.sizeof(MonitorInfo))
        hmon = u.MonitorFromPoint(w.POINT(x, y), 2)
        if hmon and u.GetMonitorInfoW(hmon, c.byref(mi)):
            l, t, r_, b = mi.rcWork.left, mi.rcWork.top, mi.rcWork.right, mi.rcWork.bottom
        else:
            l, t, r_, b = 0, 0, root.winfo_screenwidth(), root.winfo_screenheight() - 50
        nx = l + 14 if x > (l + r_) // 2 else max(l + 14, r_ - mw - 14)
        ny = t + 14 if y > (t + b) // 2 else max(t + 14, b - mh - 14)
        u.SetWindowPos(hwnd, None, nx, ny, 0, 0, 0x15)


class Ventana:
    def __init__(self, hwnd, practica=None, seguir_dialogos=False):
        self.hwnd = hwnd
        self.pid = proceso(hwnd)
        self.practica = practica
        self.seguir_dialogos = seguir_dialogos
        self.actual = hwnd
        if not self.pid or (self.pid == os.getpid() and hwnd != practica):
            raise RuntimeError("Elige otra ventana para iniciar.")
        if activa() != self.hwnd:
            raise RuntimeError("Cambió la ventana activa. Se devolvió el control.")
        self.comprobar()

    def _objetivo_activo(self):
        fg = activa()
        if fg == self.hwnd:
            return self.hwnd
        if self.seguir_dialogos and fg and pertenece(fg, self.hwnd, self.pid):
            return fg
        return None

    def admite_hwnd(self, hwnd):
        if hwnd == self.actual or hwnd == self.hwnd:
            return True
        return self.seguir_dialogos and pertenece(hwnd, self.hwnd, self.pid)

    def comprobar(self):
        objetivo = self._objetivo_activo()
        if (not objetivo or proceso(self.hwnd) != self.pid
                or u.IsIconic(objetivo) or not u.IsWindowVisible(objetivo)):
            raise RuntimeError("Cambió la ventana activa. Se devolvió el control.")
        self.actual = objetivo
        return posicion(objetivo)

    def capturar(self):
        # PW_CLIENTONLY | PW_RENDERFULLCONTENT con respaldo BitBlt para diálogos nativos.
        rect = self.comprobar()
        x, y, ancho, alto = rect
        if min(ancho, alto) < 50 or ancho * alto > 25_000_000:
            raise RuntimeError("Ajusta el tamaño de la ventana.")
        frame = None
        info = (c.c_int32 * 10)(40, ancho, -alto, 1 | (32 << 16))
        bits = PTR()
        dc = u.GetDC(self.actual)
        mem = g.CreateCompatibleDC(dc)
        bmp = g.CreateDIBSection(dc, c.byref(info), 0, c.byref(bits), None, 0)
        prev = g.SelectObject(mem, bmp) if bmp and mem else None
        try:
            if prev and u.PrintWindow(self.actual, mem, 3):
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
                u.ReleaseDC(self.actual, dc)
        if frame is None or frame[::6, ::6].max() < 5:
            if self.practica:
                raise RuntimeError("Captura negra. Comprueba que la app permite capturar su contenido.")
            frame = capturar_pantalla_rect(x, y, ancho, alto)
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
        if not (0 <= px < ancho and 0 <= py < alto):
            raise RuntimeError("El control está tapado o fuera de la ventana.")
        bajo = sobre(x+px, y+py)
        if bajo != self.actual:
            raw_hwnd = u.WindowFromPoint(w.POINT(x+px, y+py))
            es_tooltip = clase(raw_hwnd).lower() == "tooltips_class32"
            if not es_tooltip and not (
                    self.seguir_dialogos and pertenece(bajo, self.actual, proceso(self.actual))):
                raise RuntimeError("El control está tapado o fuera de la ventana.")
        return x+px, y+py


class Pantalla:
    """Captura y control sobre todo el escritorio, excluyendo la propia ventana de Vision Bot."""
    def __init__(self, propia_hwnd=None):
        self.propia_hwnd = raiz(propia_hwnd) if propia_hwnd else None
        self.propia_pid = os.getpid()
        self.hwnd = activa()
        self.actual = self.hwnd
        self.ultima_mascara = None

    def admite_hwnd(self, hwnd):
        if not hwnd:
            return False
        if self.propia_hwnd and raiz(hwnd) == self.propia_hwnd:
            return False
        return proceso(hwnd) != self.propia_pid

    def comprobar(self):
        self.actual = activa()
        return pantalla_virtual()

    def capturar(self):
        rect = self.comprobar()
        vx, vy, vw, vh = rect
        frame = capturar_pantalla_rect(vx, vy, vw, vh)
        self.ultima_mascara = None
        # Ocultar el propio panel compacto en la captura para no coincidir con su vista previa.
        if self.propia_hwnd and u.IsWindowVisible(self.propia_hwnd) and not u.IsIconic(self.propia_hwnd):
            propia = rect_ventana(self.propia_hwnd)
            if propia:
                l, t, ri, b = propia
                x0, y0 = max(0, l - vx), max(0, t - vy)
                x1, y1 = min(vw, ri - vx), min(vh, b - vy)
                if x0 < x1 and y0 < y1:
                    frame[y0:y1, x0:x1] = (25, 16, 11)
                    self.ultima_mascara = (x0, y0, x1, y1)
        return frame, rect

    def verificar(self, rect, punto):
        vx, vy, vw, vh = rect
        px, py = punto
        if not (0 <= px < vw and 0 <= py < vh):
            raise RuntimeError("El punto quedó fuera de la pantalla.")
        sx, sy = vx + px, vy + py
        bajo = sobre(sx, sy)
        if bajo and ((self.propia_hwnd and bajo == self.propia_hwnd) or proceso(bajo) == self.propia_pid):
            raise RuntimeError("El control está tapado por Vision Bot. Aparta el panel y vuelve a intentar.")
        return sx, sy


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


def enviar(eventos, verificar_teclas=True):
    if verificar_teclas:
        for vk in (1, 2, 4, 16, 17, 18, 91, 92):
            if u.GetAsyncKeyState(vk) & 0x8000:
                raise RuntimeError("Suelta los botones y las teclas modificadoras antes de ejecutar.")
    n = len(eventos)
    if u.SendInput(n, (Input * n)(*eventos), c.sizeof(Input)) != n:
        raise RuntimeError("Windows bloqueó la entrada. Revisa los permisos de la ventana.")


def mover(punto):
    for _ in range(2):
        if u.SetCursorPos(*punto):
            actual = cursor()
            if max(abs(actual[0] - punto[0]), abs(actual[1] - punto[1])) <= 2:
                return
    raise RuntimeError("No se pudo situar el puntero.")


def clic(duracion=.035):
    enviar([Input(0, Entrada(mouse=Mouse(flags=2)))])
    try:
        if duracion > 0:
            time.sleep(duracion)
    finally:
        enviar([Input(0, Entrada(mouse=Mouse(flags=4)))], verificar_teclas=False)


def doble_clic():
    clic(.025)
    time.sleep(.055)
    clic(.025)


def clic_derecho(duracion=.035):
    enviar([Input(0, Entrada(mouse=Mouse(flags=8)))])
    try:
        if duracion > 0:
            time.sleep(duracion)
    finally:
        enviar([Input(0, Entrada(mouse=Mouse(flags=16)))], verificar_teclas=False)


def arrastrar(origen, destino, pasos=18, pausa=.018, al_mover=None, revisar=None):
    mover(origen)
    if al_mover:
        al_mover(origen)
    time.sleep(.04)
    if revisar:
        revisar()
    enviar([Input(0, Entrada(mouse=Mouse(flags=2)))])
    try:
        time.sleep(.06)
        x0, y0 = origen
        x1, y1 = destino
        for i in range(1, pasos + 1):
            t = i / pasos
            s = t * t * (3 - 2 * t)
            p = (round(x0 + (x1 - x0) * s), round(y0 + (y1 - y0) * s))
            mover(p)
            if al_mover:
                al_mover(p)
            time.sleep(pausa)
            if revisar:
                revisar()
        time.sleep(.08)
    finally:
        enviar([Input(0, Entrada(mouse=Mouse(flags=4)))], verificar_teclas=False)


def scroll(pasos):
    if not isinstance(pasos, int) or not -20 <= pasos <= 20 or pasos == 0:
        raise ValueError("El desplazamiento debe ser un entero entre -20 y 20.")
    delta = (pasos * 120) & 0xFFFFFFFF
    enviar([Input(0, Entrada(mouse=Mouse(data=delta, flags=0x0800)))])


TECLAS_VK = {
    "enter": ((0x0D, 0), (0x0D, 2)),
    "tab": ((0x09, 0), (0x09, 2)),
    "escape": ((0x1B, 0), (0x1B, 2)),
    "ctrl+s": ((0x11, 0), (0x53, 0), (0x53, 2), (0x11, 2)),
    "ctrl+a": ((0x11, 0), (0x41, 0), (0x41, 2), (0x11, 2)),
    "ctrl+c": ((0x11, 0), (0x43, 0), (0x43, 2), (0x11, 2)),
    "ctrl+v": ((0x11, 0), (0x56, 0), (0x56, 2), (0x11, 2)),
    "ctrl+w": ((0x11, 0), (0x57, 0), (0x57, 2), (0x11, 2)),
    "ctrl+tab": ((0x11, 0), (0x09, 0), (0x09, 2), (0x11, 2)),
    "ctrl+l": ((0x11, 0), (0x4C, 0), (0x4C, 2), (0x11, 2)),
    "alt+d": ((0x12, 0), (0x44, 0), (0x44, 2), (0x12, 2)),
    "retroceso": ((0x08, 0), (0x08, 2)),
    "suprimir": ((0x2E, 0), (0x2E, 2)),
    "arriba": ((0x26, 0), (0x26, 2)),
    "abajo": ((0x28, 0), (0x28, 2)),
    "avpag": ((0x22, 0), (0x22, 2)),
    "repag": ((0x21, 0), (0x21, 2)),
}


def enviar_tecla(nombre):
    secuencia = TECLAS_VK.get(nombre)
    if not secuencia:
        raise ValueError("Tecla no admitida.")
    enviar([Input(1, Entrada(tecla=Tecla(vk=vk, flags=flags))) for vk, flags in secuencia])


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


def teclear_caracter_real(caracter):
    """Envía código VK real para dígitos ASCII (activa listeners JS de autocompletado)."""
    if len(caracter) == 1 and caracter.isascii() and caracter.isdigit():
        vk = ord(caracter)
        enviar([
            Input(1, Entrada(tecla=Tecla(vk=vk, flags=0))),
            Input(1, Entrada(tecla=Tecla(vk=vk, flags=2))),
        ])
        return
    enviar_unicode(caracter)


def control_v():
    eventos = ((0x11, 0), (0x56, 0), (0x56, 2), (0x11, 2))
    enviar([Input(1, Entrada(tecla=Tecla(vk=vk, flags=flags))) for vk, flags in eventos])


class SoltarArchivos:
    """Recibe archivos arrastrados desde Windows Explorer mediante WM_DROPFILES."""
    def __init__(self, root, recibir):
        self.root = root
        self.recibir = recibir
        self.hwnd = None
        self.activo = False
        self._id = 5102
        self._proc = SUBCLASS(self._atender)
        try:
            root.update_idletasks()
            hwnd = raiz(root.winfo_id())
            if not hwnd:
                return
            for msg in (0x0233, 0x004A, 0x0049):
                u.ChangeWindowMessageFilterEx(hwnd, msg, 1, None)
            sh.DragAcceptFiles(hwnd, True)
            if cc.SetWindowSubclass(hwnd, self._proc, self._id, 0):
                self.hwnd = hwnd
                self.activo = True
                root.bind("<Destroy>", self._al_destruir, add="+")
        except OSError:
            self.activo = False

    def _atender(self, hwnd, msg, wp, lp, uid, ref):
        if msg == 0x0233:  # WM_DROPFILES
            try:
                total = sh.DragQueryFileW(wp, 0xFFFFFFFF, None, 0)
                rutas = []
                for i in range(min(total, 50)):
                    n = sh.DragQueryFileW(wp, i, None, 0)
                    if n:
                        buf = c.create_unicode_buffer(n + 1)
                        sh.DragQueryFileW(wp, i, buf, n + 1)
                        rutas.append(Path(buf.value))
                if rutas:
                    self.recibir(rutas)
            finally:
                sh.DragFinish(wp)
            return 0
        if msg == 0x0082:  # WM_NCDESTROY
            self.cerrar()
        return cc.DefSubclassProc(hwnd, msg, wp, lp)

    def _al_destruir(self, event):
        if event.widget is self.root:
            self.cerrar()

    def cerrar(self):
        if self.activo and self.hwnd:
            self.activo = False
            try:
                cc.RemoveWindowSubclass(self.hwnd, self._proc, self._id)
                sh.DragAcceptFiles(self.hwnd, False)
            except OSError:
                pass
            self.hwnd = None


class Controles:
    """Escucha solo durante una sesión. No intercepta texto ni suprime clics físicos (salvo F12)."""
    def __init__(self):
        self.fin = threading.Event()
        self.pausa = threading.Event()
        self.guardar = threading.Event()
        self.listo = threading.Event()
        self.aceptar = threading.Event()
        self.corregir = threading.Event()
        self.clics = Queue()
        self.grabando = False
        # Aprende también de clics inyectados por otros agentes (SendInput / mouse_event):
        # ChatGPT/Claude computer use locales, AutoHotkey, Power Automate, etc.
        self.grabar_inyectados = True
        self.vigilando = False
        self.modo_pausa = False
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
        self.pausa.clear()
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
                inyectado = bool(flags & 0x3)  # LLMHF_INJECTED | LLMHF_LOWER_IL_INJECTED
                if not inyectado and self.vigilando:
                    if self.modo_pausa:
                        if wp in (0x201, 0x204, 0x207):
                            self.pausa.set()
                    else:
                        self.fin.set()
                # Durante la grabación Vision Bot no inyecta clics propios, así que todo clic
                # inyectado proviene de otro agente o automatizador y también se aprende.
                if (self.grabando and wp in (0x201, 0x204)
                        and (not inyectado or self.grabar_inyectados)):
                    tipo_ev = "clic_derecho" if wp == 0x204 else "clic"
                    origen = "agente" if inyectado else "usuario"
                    self.clics.put((time.monotonic(), pos.x, pos.y, activa(), sobre(pos.x, pos.y),
                                    tipo_ev, origen))
            return u.CallNextHookEx(None, n, wp, lp)

        @HOOK
        def teclado(n, wp, lp):
            if n >= 0 and wp in (0x0100, 0x0104):
                # KBDLLHOOKSTRUCT: vkCode (0), scanCode (4), flags (8).
                vk = w.DWORD.from_address(lp).value
                flags = w.DWORD.from_address(lp + 8).value
                if vk == 0x7B and not (flags & 0x10):  # VK_F12 físico (no inyectado)
                    self.fin.set()
                    self.pausa.clear()
                    return 1
            return u.CallNextHookEx(None, n, wp, lp)

        hook = None
        hook_kb = None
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
            hook_kb = u.SetWindowsHookExW(13, teclado, None, 0)
            self.listo.set()
            msg = w.MSG()
            while u.GetMessageW(c.byref(msg), None, 0, 0) > 0:
                if msg.message == 0x312:
                    if msg.wParam == 7:
                        self.corregir.set()
                    elif msg.wParam == 8:
                        if self.pausa.is_set():
                            self.pausa.clear()
                        self.aceptar.set()
                    elif msg.wParam == 9:
                        self.guardar.set()
                    elif msg.wParam == 10:
                        if self.modo_pausa:
                            if self.pausa.is_set():
                                self.pausa.clear()
                            else:
                                self.pausa.set()
                        else:
                            self.fin.set()
                else:
                    u.TranslateMessage(c.byref(msg))
                    u.DispatchMessageW(c.byref(msg))
        finally:
            self.fin.set()
            self.pausa.clear()
            if hook_kb:
                u.UnhookWindowsHookEx(hook_kb)
            if hook:
                u.UnhookWindowsHookEx(hook)
            for key in atajos:
                u.UnregisterHotKey(None, key)
            self.listo.set()
