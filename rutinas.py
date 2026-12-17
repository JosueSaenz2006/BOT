"""Rutinas editables. Lee v1 (PNG incrustado) y escribe v2 (JSON + imágenes locales)."""
import base64
from dataclasses import dataclass, field, replace
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from uuid import uuid4

import cv2 as cv
import numpy as np

BASE = Path(__file__).resolve().parent
DATOS = BASE / "datos"
RECURSOS = BASE / "plantillas"
TIPOS = {
    "clic": "Clic", "aprender": "Enseñar", "punto": "Punto fijo",
    "pausa": "Pausa", "espera": "Espera", "radio": "Selección",
    "ruc": "Escribir RUC", "texto": "Escribir texto", "guardar": "Confirmar clic"
}
VISUALES = {"clic", "radio", "ruc", "texto", "guardar"}
ESCRITURAS = {"pegar": "Pegar · Ctrl+V", "teclear": "Teclear · 0,75–1,25 s"}
ENTRE_ACCIONES = (1.0, 2.5)
ENTRE_TECLAS = (.75, 1.25)
MAX_PASOS = 100


def par(valor):
    if (not isinstance(valor, (tuple, list)) or len(valor) != 2
            or any(type(n) is not int or not 0 <= n <= 100000 for n in valor)):
        raise ValueError("X e Y deben ser dos enteros entre 0 y 100000.")
    return tuple(valor)


def validar_nombre(nombre, maximo):
    if not isinstance(nombre, str) or not nombre.strip() or len(nombre) > maximo:
        raise ValueError(f"Escribe un nombre de 1 a {maximo} caracteres.")


@dataclass
class Paso:
    nombre: str
    imagen: np.ndarray | None = None
    punto: tuple[int, int] = (0, 0)
    tipo: str = "clic"
    espera: float = .75
    posicion: tuple[int, int] | None = None
    texto: str = ""
    espera_aleatoria: bool = True
    escritura: str = "pegar"

    def validar(self):
        if self.tipo not in TIPOS:
            raise ValueError("Acción desconocida.")
        validar_nombre(self.nombre, 200)
        if type(self.espera) not in (int, float) or not 0 <= self.espera <= 30:
            raise ValueError("La espera debe estar entre 0 y 30 segundos.")
        if type(self.espera_aleatoria) is not bool:
            raise ValueError("espera_aleatoria requiere true o false.")
        if self.escritura not in ESCRITURAS:
            raise ValueError("Usa pegar o teclear como modo de escritura.")
        if self.posicion is not None:
            par(self.posicion)
        if self.tipo == "punto" and self.posicion is None:
            raise ValueError("El punto fijo requiere una posición de ventana.")
        if self.tipo == "texto" and (not isinstance(self.texto, str) or not self.texto.strip()
                or not self.texto.isprintable() or len(self.texto) > 200):
            raise ValueError("Escribe de 1 a 200 caracteres visibles, sin saltos de línea.")
        if self.tipo not in VISUALES:
            return
        if self.imagen is None:
            raise ValueError("Elige un botón o captura uno con F8.")
        h, w = self.imagen.shape[:2]
        x, y = par(self.punto)
        if not (7 <= w <= 500 and 7 <= h <= 300 and x < w and y < h):
            raise ValueError(f"El clic debe estar dentro de la imagen de {w} × {h} píxeles.")


def directorio(ruta):
    if ruta.resolve() != ruta or not ruta.is_relative_to(BASE):
        raise ValueError("Se requiere una carpeta local dentro del proyecto.")
    ruta.mkdir(exist_ok=True, parents=True)
    return ruta


def escribir(ruta, contenido):
    temporal = ruta.with_name(uuid4().hex + ".tmp")
    with temporal.open("xb") as f:
        f.write(contenido)
    temporal.replace(ruta)


def decodificar(raw):
    if (not raw.startswith(b"\x89PNG\r\n\x1a\n") or len(raw) > 1_000_000
            or not 7 <= int.from_bytes(raw[16:20], "big") <= 500
            or not 7 <= int.from_bytes(raw[20:24], "big") <= 300):
        raise ValueError("Usa un recorte PNG de 7 × 7 a 500 × 300 píxeles, hasta 1 MB.")
    img = cv.imdecode(np.frombuffer(raw, np.uint8), cv.IMREAD_COLOR)
    if img is None:
        raise ValueError("No se pudo leer el PNG.")
    return img


def leer_png(archivo):
    ruta = Path(archivo).resolve()
    if (not ruta.is_relative_to(BASE) or ruta.suffix.lower() != ".png"
            or not ruta.is_file() or ruta.stat().st_size > 1_000_000):
        raise ValueError("Elige un PNG de hasta 1 MB dentro de VISION-bot.")
    return decodificar(ruta.read_bytes())


def archivo_imagen(imagen, guardar):
    ok, buffer = cv.imencode(".png", imagen)
    if not ok:
        raise ValueError("No se pudo guardar la plantilla.")
    raw = buffer.tobytes()
    nombre = hashlib.sha256(raw).hexdigest()[:32] + ".png"
    if guardar:
        ruta = directorio(DATOS / "imagenes") / nombre
        if ruta.is_symlink():
            raise ValueError("Plantilla enlazada no válida.")
        if not ruta.exists() or ruta.read_bytes() != raw:
            escribir(ruta, raw)
    return "imagenes/" + nombre


@dataclass
class Rutina:
    nombre: str
    pasos: list[Paso] = field(default_factory=list)
    archivo: Path | None = None
    objetivo: str = ""

    @staticmethod
    def nueva():
        return Rutina(datetime.now().strftime("Grabación %d-%m · %H.%M.%S"))

    def copia(self, nombre=None):
        return Rutina(nombre or self.nombre, [replace(p) for p in self.pasos],
                      self.archivo if nombre is None else None, self.objetivo if nombre is None else "")

    def validar(self):
        validar_nombre(self.nombre, 80)
        if not isinstance(self.objetivo, str) or len(self.objetivo) > 1200:
            raise ValueError("El objetivo admite hasta 1200 caracteres.")
        if len(self.pasos) > MAX_PASOS:
            raise ValueError(f"Máximo de {MAX_PASOS} pasos.")
        for i, paso in enumerate(self.pasos, 1):
            try:
                paso.validar()
            except ValueError as exc:
                raise ValueError(f"Paso {i}. {exc}") from exc

    def texto(self, guardar_imagenes=False):
        self.validar()
        filas = []
        for p in self.pasos:
            fila = dict(nombre=p.nombre, tipo=p.tipo, espera=p.espera)
            if p.tipo not in ("espera", "pausa"):
                fila["espera_aleatoria"] = p.espera_aleatoria
            if p.tipo in ("ruc", "texto"):
                fila["escritura"] = p.escritura
            if p.tipo in VISUALES:
                fila.update(imagen=archivo_imagen(p.imagen, guardar_imagenes), punto=p.punto)
            if p.posicion is not None:
                fila["posicion_ventana"] = p.posicion
            if p.tipo == "texto":
                fila["texto"] = p.texto
            filas.append(fila)
        texto = json.dumps(dict(version=2, nombre=self.nombre, objetivo=self.objetivo, pasos=filas),
                           ensure_ascii=False, indent=2)
        # Las parejas de coordenadas ocupan una sola línea sin tocar el texto del usuario.
        return re.sub(r"\[\n\s*(\d+),\s*(\d+)\s*\]", r"[\1, \2]", texto) + "\n"

    def guardar(self):
        directorio(DATOS)
        ruta = self.archivo or DATOS / (uuid4().hex + ".json")
        if ruta.resolve().parent != DATOS or ruta.suffix != ".json" or ruta.is_symlink():
            raise ValueError("Ubicación de rutina no válida.")
        if self.archivo and not ruta.exists():
            raise ValueError("El JSON ya no existe. Vuelve a abrir el panel.")
        escribir(ruta, self.texto(True).encode("utf-8"))
        self.archivo = ruta

    def archivar(self):
        if self.archivo is None or self.archivo.resolve().parent != DATOS:
            raise ValueError("Solo puedes archivar rutinas guardadas.")
        ruta = directorio(DATOS / "papelera") / (uuid4().hex + ".json")
        self.archivo.rename(ruta)


def desde_texto(texto, archivo=None):
    obj = json.loads(texto)
    if not isinstance(obj, dict) or obj.get("version") not in (1, 2):
        raise ValueError("Se requiere un JSON de versión 1 o 2.")
    if not isinstance(obj.get("pasos"), list) or len(obj["pasos"]) > MAX_PASOS:
        raise ValueError("Revisa la lista de pasos.")
    r = Rutina(obj.get("nombre"), archivo=archivo, objetivo=obj.get("objetivo", ""))
    for i, fila in enumerate(obj["pasos"], 1):
        try:
            if not isinstance(fila, dict) or fila.get("tipo") not in TIPOS:
                raise ValueError("Revisa el campo tipo.")
            tipo = fila["tipo"]
            img = None
            punto = (0, 0)
            if tipo in VISUALES:
                punto = par(fila["punto"])
                if obj["version"] == 1:
                    img = decodificar(base64.b64decode(fila["png"], validate=True))
                else:
                    nombre = fila["imagen"]
                    if not re.fullmatch(r"imagenes/[\w .-]+\.png", nombre):
                        raise ValueError("La imagen debe estar en datos/imagenes.")
                    ruta = DATOS / nombre
                    if ruta.resolve().parent != DATOS / "imagenes":
                        raise ValueError("No se admiten rutas externas.")
                    img = leer_png(ruta)
            pos = fila.get("posicion_ventana")
            espera = fila.get("espera", .75)
            paso = Paso(fila["nombre"], img, punto, tipo, espera, par(pos) if pos is not None else None,
                        texto=fila.get("texto", "") if tipo == "texto" else "",
                        espera_aleatoria=fila.get("espera_aleatoria", True),
                        escritura=fila.get("escritura", "pegar"))
            paso.validar()
            r.pasos.append(paso)
        except (KeyError, TypeError, OSError, cv.error, ValueError) as e:
            raise ValueError(f"Paso {i}. {e}") from e
    r.validar()
    return r


def cargar(archivo):
    if archivo.resolve().parent != DATOS or archivo.stat().st_size > 12_000_000:
        raise ValueError("Archivo no válido.")
    return desde_texto(archivo.read_text(encoding="utf-8-sig"), archivo)


def clave(texto):
    texto = unicodedata.normalize("NFKD", texto).casefold()
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).split())


def catalogo(rutinas):
    """Solo los nombres inequívocos se sustituyen automáticamente."""
    opciones = {}
    for r in rutinas:
        for p in r.pasos:
            if p.tipo not in VISUALES or p.tipo == "texto":
                continue
            k = clave(p.nombre)
            anterior = opciones.get(k)
            if k in opciones and (anterior is None or anterior.tipo != p.tipo
                    or anterior.punto != p.punto or not np.array_equal(anterior.imagen, p.imagen)):
                opciones[k] = None
            else:
                opciones[k] = p
    return {k:v for k,v in opciones.items() if v is not None}


def secuencia(texto, opciones):
    nombres = [n.strip() for n in re.split(r"[,;\n→]+", texto) if n.strip()]
    pasos = []
    for nombre in nombres:
        p = opciones.get(clave(nombre))
        pasos.append(replace(p) if p else Paso(nombre, tipo="aprender"))
    return pasos


def recordar(meta, rutinas):
    """Un objetivo conocido recupera una demostración editable sin consultar Colab."""
    iguales = [r for r in rutinas if r.pasos and r.objetivo and clave(r.objetivo) == clave(meta)]
    if len(iguales) > 1:
        raise ValueError("Hay varias rutinas para ese objetivo. Elige una en Rutinas.")
    return iguales[0] if iguales else None


def ejemplo(nombre, recurso, zona, punto, tipo="clic"):
    frame = cv.imdecode(np.frombuffer((RECURSOS / (recurso + ".png")).read_bytes(), np.uint8), cv.IMREAD_COLOR)
    x, y, w, h = zona
    return Paso(nombre, frame[y:y+h, x:x+w].copy(), (punto[0]-x, punto[1]-y), tipo)


def consulta():
    return Rutina("Consulta por RUC", [
        ejemplo("Elegir R.U.C.", "ruc", (7, 8, 81, 28), (22, 22), "radio"),
        ejemplo("Ingresar el RUC", "campo_ruc", (15, 21, 124, 21), (66, 31), "ruc"),
        Paso("Elige la empresa correcta y completa cualquier verificación. Pulsa F8 para continuar.", tipo="pausa"),
        ejemplo("Consultar", "consultar", (18, 17, 115, 37), (72, 35)),
        ejemplo("Imprimir certificado", "certificado", (17, 13, 205, 40), (113, 32)),
        ejemplo("Continuar", "continuar", (9, 11, 127, 40), (76, 31)),
        ejemplo("Imprimir desde el visor PDF", "impresora", (0, 0, 83, 40), (63, 20)),
        Paso("Selecciona «Save as PDF» y revisa la vista previa. Pulsa F8 con el botón Save visible.", tipo="pausa"),
        ejemplo("Guardar como PDF", "guardar", (19, 13, 90, 51), (65, 39), "guardar"),
        Paso("Elige el nombre y la carpeta y guarda el archivo tú mismo. F8 para finalizar.", tipo="pausa")
    ])


def practica():
    return Rutina("Práctica guiada", consulta().pasos[3:6])
