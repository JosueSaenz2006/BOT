"""Originales locales en memoria, recortes interactivos y exportación PNG ≤ 500 × 500 y ≤ 1 MB."""
from io import BytesIO
from pathlib import Path
import re
from uuid import uuid4

import cv2 as cv
import numpy as np
from PIL import Image, ImageOps

import rutinas as r

FORMATOS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
CUADRADO, LIBRE, COMPLETA = "500 × 500", "Libre", "Completa"


def es_imagen_soportada(archivo):
    return Path(archivo).suffix.lower() in FORMATOS


def abrir_imagen(archivo):
    """Solo el archivo elegido. Las rutas del JSON siguen pasando por leer_png."""
    ruta = Path(archivo)
    if ruta.suffix.lower() not in FORMATOS or str(ruta).startswith("\\\\"):
        raise ValueError("Elige un PNG, JPG, WebP o BMP de una unidad local.")
    if ruta.is_symlink() or not ruta.is_file() or ruta.stat().st_size > 40_000_000:
        raise ValueError("Elige una imagen local de hasta 40 MB.")
    try:
        with Image.open(ruta, formats=("PNG", "JPEG", "WEBP", "BMP")) as img:
            if img.width * img.height > 25_000_000:
                raise ValueError("El original supera 25 megapíxeles.")
            imagen = ImageOps.exif_transpose(img)
            if imagen.has_transparency_data:
                rgba = imagen.convert("RGBA")
                imagen = Image.new("RGB", rgba.size, "white")
                imagen.paste(rgba, mask=rgba.getchannel("A"))
            return imagen.convert("RGB")
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError("No se pudo leer la imagen. Comprueba el formato y el archivo.") from exc


def codificar_cumpliendo(imagen_bgr, limite=r.MAX_BYTES):
    """Garantiza un PNG de 7×7 a 500×500 píxeles que nunca supera el límite de 1 MB."""
    h, w = imagen_bgr.shape[:2]
    r.validar_tamano(w, h)
    ok, buf = cv.imencode(".png", imagen_bgr, [cv.IMWRITE_PNG_COMPRESSION, 9])
    if not ok:
        raise ValueError("No se pudo codificar el PNG.")
    raw = buf.tobytes()
    if len(raw) <= limite:
        return imagen_bgr, raw

    # Si el PNG sin pérdida supera 1 MB, cuantiza paleta PNG manteniendo las dimensiones exactas.
    rgb = Image.fromarray(cv.cvtColor(imagen_bgr, cv.COLOR_BGR2RGB))
    for colores in (256, 192, 128, 64, 32):
        cuant = rgb.quantize(colors=colores, method=Image.Quantize.MEDIANCUT)
        salida = BytesIO()
        cuant.save(salida, format="PNG", optimize=True, compress_level=9)
        raw = salida.getvalue()
        if len(raw) <= limite:
            bgr = cv.cvtColor(np.asarray(cuant.convert("RGB")), cv.COLOR_RGB2BGR)
            return bgr, raw

    # Respaldo final: reducir suavemente manteniendo proporción hasta entrar en el límite.
    actual = rgb
    while min(actual.size) > r.MIN_LADO:
        nw = max(r.MIN_LADO, round(actual.width * .9))
        nh = max(r.MIN_LADO, round(actual.height * .9))
        if (nw, nh) == actual.size:
            break
        actual = actual.resize((nw, nh), Image.Resampling.LANCZOS)
        cuant = actual.quantize(colors=128, method=Image.Quantize.MEDIANCUT)
        salida = BytesIO()
        cuant.save(salida, format="PNG", optimize=True, compress_level=9)
        raw = salida.getvalue()
        if len(raw) <= limite:
            bgr = cv.cvtColor(np.asarray(cuant.convert("RGB")), cv.COLOR_RGB2BGR)
            return bgr, raw
    raise ValueError("No se pudo reducir el PNG por debajo de 1 MB.")


def limpiar_nombre(nombre):
    return re.sub(r"[^\w -]+", "-", (nombre or "").strip()).strip(" -")[:55] or "imagen"


def exportar(paso, carpeta=None, nombre=None):
    _, datos = codificar_cumpliendo(paso.imagen)
    destino_dir = r.directorio(carpeta or (r.DATOS / "recortes"))
    base = limpiar_nombre(nombre or paso.nombre)
    ruta = destino_dir / f"{base}.png"
    if ruta.exists():
        ruta = destino_dir / f"{base}-{uuid4().hex[:6]}.png"
    with ruta.open("xb") as f:
        f.write(datos)
    return ruta, len(datos)


def guardar_en(paso, destino):
    """Guardado manual en la ruta elegida por el usuario."""
    ruta = Path(destino)
    if str(ruta).startswith("\\\\"):
        raise ValueError("Guarda el archivo en una unidad local.")
    if ruta.suffix.lower() != ".png":
        ruta = ruta.with_suffix(".png")
    if ruta.is_symlink():
        raise ValueError("No se puede sobrescribir un enlace simbólico.")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    _, datos = codificar_cumpliendo(paso.imagen)
    r.escribir(ruta, datos)
    return ruta, len(datos)


def adaptar_imagen(archivo, modo=CUADRADO, limite=r.MAX_BYTES):
    """Función directa para adaptar cualquier imagen local a ≤ 500 × 500 px y ≤ 1 MB."""
    recorte = Recorte.de_archivo(archivo, modo)
    return recorte.resultado_con_peso(limite)


def formato_peso(n_bytes):
    if n_bytes < 1024:
        return f"{n_bytes} B"
    if n_bytes < 1_000_000:
        return f"{n_bytes / 1024:.1f} KB".replace(".", ",")
    return f"{n_bytes / 1_000_000:.2f} MB".replace(".", ",")


def limitar(n, minimo, maximo):
    return max(minimo, min(round(n), maximo))


class Recorte:
    """La selección se mide en píxeles del original, con los bordes finales excluidos."""
    def __init__(self, imagen, nombre, modo=CUADRADO, punto=None):
        self.imagen = imagen
        self.nombre = (nombre or "imagen")[:200]
        self.punto = punto
        self.reiniciar(modo)

    @classmethod
    def de_archivo(cls, archivo, modo=CUADRADO):
        return cls(abrir_imagen(archivo), Path(archivo).stem, modo)

    @classmethod
    def de_paso(cls, paso):
        rgb = Image.fromarray(cv.cvtColor(paso.imagen, cv.COLOR_BGR2RGB))
        return cls(rgb, paso.nombre, LIBRE, paso.punto)

    def reiniciar(self, modo):
        self.modo = modo
        w, h = self.imagen.size
        if modo == CUADRADO:
            lado = min(w, h)
            x, y = (w-lado)//2, (h-lado)//2
            self.caja = (x, y, x+lado, y+lado)
        else:
            self.caja = (0, 0, w, h)

    def rotar(self, derecha=True):
        op = Image.Transpose.ROTATE_270 if derecha else Image.Transpose.ROTATE_90
        self.imagen = self.imagen.transpose(op)
        self.punto = None
        self.reiniciar(self.modo)

    def mover(self, caja, dx, dy):
        if self.modo == COMPLETA:
            return
        a, b, x, y = caja
        dx = limitar(dx, -a, self.imagen.width-x)
        dy = limitar(dy, -b, self.imagen.height-y)
        self.caja = a+dx, b+dy, x+dx, y+dy

    def seleccionar(self, ancla, destino):
        if self.modo == COMPLETA:
            return
        w, h = self.imagen.size
        a = limitar(ancla[0], 0, w)
        b = limitar(ancla[1], 0, h)
        x = limitar(destino[0], 0, w)
        y = limitar(destino[1], 0, h)
        sx = -1 if a == w else (1 if x > a or a == 0 else -1)
        sy = -1 if b == h else (1 if y > b or b == 0 else -1)
        mx, my = (w-a if sx == 1 else a), (h-b if sy == 1 else b)
        if not mx or not my:
            return
        if self.modo == CUADRADO:
            dx = dy = min(mx, my, max(1, abs(x-a), abs(y-b)))
        else:
            dx, dy = min(mx, max(1, abs(x-a))), min(my, max(1, abs(y-b)))
        x, y = a+dx*sx, b+dy*sy
        self.caja = min(a, x), min(b, y), max(a, x), max(b, y)

    def redimensionar_esquina(self, esquina, x, y):
        if self.modo == COMPLETA:
            return
        a, b, c_, d = self.caja
        anclas = {
            "nw": (c_, d),
            "ne": (a, d),
            "sw": (c_, b),
            "se": (a, b),
        }
        ancla = anclas.get(esquina)
        if ancla:
            self.seleccionar(ancla, (x, y))

    def tamano_salida(self):
        a, b, x, y = self.caja
        w, h = max(1, x-a), max(1, y-b)
        if self.modo in (CUADRADO, COMPLETA):
            return r.MAX_LADO, r.MAX_LADO
        factor = min(1, r.MAX_LADO / max(w, h))
        return max(1, round(w*factor)), max(1, round(h*factor))

    def _generar_pil(self):
        a, b, x, y = self.caja
        w, h = x-a, y-b
        factor = r.MAX_LADO / max(w, h)
        if self.modo == LIBRE:
            factor = min(1, factor)
        tw, th = max(1, round(w*factor)), max(1, round(h*factor))
        if self.modo == LIBRE:
            r.validar_tamano(tw, th)
        salida = self.imagen.resize((tw, th), Image.Resampling.LANCZOS, box=self.caja, reducing_gap=2)
        ox = oy = 0
        if self.modo == COMPLETA:
            ox, oy = (r.MAX_LADO-tw)//2, (r.MAX_LADO-th)//2
            fondo = Image.new("RGB", (r.MAX_LADO, r.MAX_LADO), "white")
            fondo.paste(salida, (ox, oy))
            salida = fondo
        punto = salida.width//2, salida.height//2
        if self.punto:
            u_, v = self.punto
            if a <= u_ < x and b <= v < y:
                punto = ox+(u_-a)*tw//w, oy+(v-b)*th//h
        return salida, punto

    def resultado_con_peso(self, limite=r.MAX_BYTES):
        salida, punto = self._generar_pil()
        bgr_inicial = cv.cvtColor(np.asarray(salida), cv.COLOR_RGB2BGR)
        bgr, raw = codificar_cumpliendo(bgr_inicial, limite)
        sh, sw = bgr.shape[:2]
        oh, ow = bgr_inicial.shape[:2]
        if (sw, sh) != (ow, oh):
            punto = (min(sw-1, round(punto[0]*sw/ow)), min(sh-1, round(punto[1]*sh/oh)))
        return r.Paso(self.nombre, bgr, punto), raw

    def resultado(self):
        return self.resultado_con_peso()[0]
