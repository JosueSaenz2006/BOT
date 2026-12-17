"""Rutinas locales. Cada sesión se guarda en un JSON con recortes PNG incrustados."""
import base64
from dataclasses import dataclass, field
from datetime import datetime
import json
from pathlib import Path
from uuid import uuid4

import cv2 as cv
import numpy as np

BASE = Path(__file__).resolve().parent
DATOS = BASE / "datos"
RECURSOS = BASE / "plantillas"


@dataclass
class Paso:
    nombre: str
    imagen: np.ndarray | None = None
    punto: tuple[int, int] = (0, 0)
    tipo: str = "clic"
    espera: float = .75

    def validar(self):
        if self.tipo not in {"clic", "pausa", "ruc", "radio", "guardar"}:
            raise ValueError("Acción desconocida")
        if not isinstance(self.nombre, str) or not 1 <= len(self.nombre) <= 200:
            raise ValueError("Descripción no válida")
        if not 0 <= self.espera <= 30:
            raise ValueError("Espera no válida")
        if self.tipo == "pausa":
            return
        h, w = self.imagen.shape[:2]
        x, y = self.punto
        if not (7 <= w <= 500 and 7 <= h <= 300 and 0 <= x < w and 0 <= y < h):
            raise ValueError("Plantilla o punto fuera de rango")


@dataclass
class Rutina:
    nombre: str
    pasos: list[Paso] = field(default_factory=list)
    archivo: Path | None = None

    @staticmethod
    def nueva():
        return Rutina(datetime.now().strftime("Grabación %d-%m · %H.%M.%S"))

    def guardar(self):
        if not self.pasos or len(self.pasos) > 100 or not self.nombre.strip():
            raise ValueError("Elige un nombre y entre 1 y 100 pasos.")
        datos = []
        for paso in self.pasos:
            paso.validar()
            png = None
            if paso.tipo != "pausa":
                ok, buffer = cv.imencode(".png", paso.imagen)
                if not ok:
                    raise ValueError("No se pudo guardar la plantilla.")
                png = base64.b64encode(buffer).decode("ascii")
            datos.append(dict(nombre=paso.nombre, tipo=paso.tipo, punto=paso.punto,
                              espera=paso.espera, png=png))
        DATOS.mkdir(exist_ok=True)
        if DATOS.resolve().parent != BASE:
            raise ValueError("Carpeta de datos no válida.")
        ruta = self.archivo or DATOS / (uuid4().hex + ".json")
        if ruta.resolve().parent != DATOS or ruta.suffix != ".json":
            raise ValueError("Ubicación de rutina no válida.")
        temporal = ruta.with_suffix(".tmp")
        with temporal.open("x", encoding="utf-8") as f:
            json.dump(dict(version=1, nombre=self.nombre, pasos=datos), f, ensure_ascii=False)
        temporal.replace(ruta)
        self.archivo = ruta


def cargar(archivo):
    if archivo.resolve().parent != DATOS or archivo.stat().st_size > 12_000_000:
        raise ValueError("Archivo no válido")
    obj = json.loads(archivo.read_text(encoding="utf-8"))
    if obj["version"] != 1 or not 1 <= len(obj["pasos"]) <= 100:
        raise ValueError("Formato desconocido")
    rutina = Rutina(str(obj["nombre"])[:64], archivo=archivo)
    for fila in obj["pasos"]:
        img = None
        if fila["tipo"] != "pausa":
            raw = base64.b64decode(fila["png"], validate=True)
            if (not raw.startswith(b"\x89PNG\r\n\x1a\n") or len(raw) > 650000
                    or int.from_bytes(raw[16:20], "big") > 500
                    or int.from_bytes(raw[20:24], "big") > 300):
                raise ValueError("PNG inválido.")
            img = cv.imdecode(np.frombuffer(raw, np.uint8), cv.IMREAD_COLOR)
            if img is None:
                raise ValueError("No se pudo leer el PNG")
        paso = Paso(fila["nombre"], img, tuple(map(int, fila["punto"])), fila["tipo"], float(fila["espera"]))
        paso.validar()
        rutina.pasos.append(paso)
    return rutina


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
