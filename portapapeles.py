"""Pegado temporal de texto en Windows, sin sustituir formatos enriquecidos."""
import ctypes as c
from ctypes import wintypes as w
from contextlib import contextmanager
import time

from windows import firma, u, PTR

k = c.WinDLL("kernel32", use_last_error=True)
CF_UNICODETEXT = 13
FORMATOS_TEXTO = {1, 7, CF_UNICODETEXT, 16}  # TEXT, OEMTEXT, UNICODETEXT y LOCALE
EXCLUIR = firma(u, "RegisterClipboardFormatW", w.UINT, w.LPCWSTR)(
    "ExcludeClipboardContentFromMonitorProcessing")

firma(u, "CreateWindowExW", w.HWND, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD,
      c.c_int, c.c_int, c.c_int, c.c_int, w.HWND, PTR, PTR, PTR)
firma(u, "DestroyWindow", w.BOOL, w.HWND)
firma(u, "OpenClipboard", w.BOOL, w.HWND)
firma(u, "CloseClipboard", w.BOOL)
firma(u, "GetClipboardOwner", w.HWND)
firma(u, "GetClipboardSequenceNumber", w.DWORD)
firma(u, "GetClipboardData", PTR, w.UINT)
firma(u, "SetClipboardData", PTR, w.UINT, PTR)
firma(u, "EmptyClipboard", w.BOOL)
firma(u, "EnumClipboardFormats", w.UINT, w.UINT)
firma(k, "GlobalSize", c.c_size_t, PTR)
firma(k, "GlobalAlloc", PTR, w.UINT, c.c_size_t)
firma(k, "GlobalLock", PTR, PTR)
firma(k, "GlobalUnlock", w.BOOL, PTR)
firma(k, "GlobalFree", PTR, PTR)


def _abrir(hwnd, limite):
    fin = time.monotonic() + limite
    while not u.OpenClipboard(hwnd):
        if time.monotonic() >= fin:
            return False
        time.sleep(.015)
    return True


def _respaldo():
    """Devuelve False si hay que teclear, None si está vacío o los bytes del texto."""
    formato = 0
    hay_texto = False
    while True:
        c.set_last_error(0)
        formato = u.EnumClipboardFormats(formato)
        if not formato:
            if c.get_last_error():
                return False
            break
        if formato not in FORMATOS_TEXTO and formato != EXCLUIR:
            return False
        hay_texto = True
    if not hay_texto:
        return None
    h = u.GetClipboardData(CF_UNICODETEXT)
    if not h or not 2 <= k.GlobalSize(h) <= 4_000_000:
        return False
    ptr = k.GlobalLock(h)
    if not ptr:
        return False
    try:
        return c.string_at(ptr, k.GlobalSize(h))
    finally:
        k.GlobalUnlock(h)


def _memoria(datos):
    h = k.GlobalAlloc(0x0002, len(datos))  # GMEM_MOVEABLE
    ptr = k.GlobalLock(h) if h else None
    if not ptr:
        if h:
            k.GlobalFree(h)
        raise OSError("No se pudo preparar el texto para pegar.")
    try:
        c.memmove(ptr, datos, len(datos))
    finally:
        k.GlobalUnlock(h)
    return h


def _poner(datos):
    if datos is None:
        if not u.EmptyClipboard():
            raise OSError("No se pudo vaciar el portapapeles.")
        return
    marca = texto = None
    try:
        marca = _memoria(bytes(4))
        texto = _memoria(datos)
        if not u.EmptyClipboard() or not u.SetClipboardData(EXCLUIR, marca):
            raise OSError("No se pudo excluir el texto del historial de Windows.")
        marca = None  # De aquí en adelante Windows es dueño de este bloque.
        if not u.SetClipboardData(CF_UNICODETEXT, texto):
            raise OSError("No se pudo copiar el texto temporal.")
        texto = None
    finally:
        for bloque in (marca, texto):
            if bloque:
                k.GlobalFree(bloque)


@contextmanager
def temporal(valor):
    """El llamador solo envía Ctrl+V cuando recibe True. No reintentar tras pegar."""
    hwnd = u.CreateWindowExW(0, "STATIC", "", 0, 0, 0, 0, 0, PTR(-3), None, None, None)
    if not hwnd:
        yield False
        return
    try:
        if not EXCLUIR or not _abrir(hwnd, .12):
            yield False
            return
        try:
            anterior = _respaldo()
            if anterior is not False:
                try:
                    _poner((valor + "\0").encode("utf-16-le"))
                except OSError:
                    _poner(anterior)
                    raise
        finally:
            u.CloseClipboard()
        if anterior is False:
            yield False
            return
        # Windows termina de registrar los formatos cuando se cierra el portapapeles.
        serie = u.GetClipboardSequenceNumber()
        try:
            if u.GetClipboardOwner() != hwnd:
                raise RuntimeError("El portapapeles cambió. Se canceló el pegado.")
            yield True
        finally:
            if not _abrir(hwnd, .7):
                raise RuntimeError("Portapapeles ocupado. No se pudo restaurar su contenido.")
            try:
                # Si otra aplicación copió algo, prevalece el contenido nuevo.
                if u.GetClipboardOwner() == hwnd and u.GetClipboardSequenceNumber() == serie:
                    _poner(anterior)
            finally:
                u.CloseClipboard()
    finally:
        u.DestroyWindow(hwnd)
