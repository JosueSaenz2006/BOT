"""Detección de controles mediante las operaciones de clase y correlación normalizada."""
import os
from dataclasses import dataclass
from pathlib import Path

os.environ["OPENCV_OPENCL_CACHE_DIR"] = str(Path(__file__).resolve().parent / ".ocl")
import cv2 as cv
import numpy as np

ESCALAS = (1.0, 0.9, 1.1, 0.8, 1.25, 1.5, 0.75, 2.0)


def iniciar_opencl():
    # La selección de OpenCL depende del hilo de ejecución.
    try:
        cv.ocl.setUseOpenCL(cv.ocl.haveOpenCL())
        if cv.ocl.useOpenCL():
            return cv.ocl.Device_getDefault().name()
    except cv.error:
        cv.ocl.setUseOpenCL(False)
    return ""


def gris(bgr):
    return cv.cvtColor(cv.UMat(bgr), cv.COLOR_BGR2GRAY)


def gradiente(bgr):
    """Adaptación del ejemplo 6 del Ing. Vladimir Robles Bykbaev."""
    suave = cv.GaussianBlur(gris(bgr), (5, 5), 1.73, sigmaY=1.73)
    gx = cv.Sobel(suave, cv.CV_16S, 1, 0, ksize=3)
    gy = cv.Sobel(suave, cv.CV_16S, 0, 1, ksize=3)
    return cv.addWeighted(cv.convertScaleAbs(gx), .5, cv.convertScaleAbs(gy), .5, 0).get()


@dataclass(frozen=True)
class Marca:
    x: int
    y: int
    w: int
    h: int
    valor: float
    punto: tuple[int, int]


class Ambiguo(ValueError):
    pass


def recorte(frame, x, y, ancho=144, alto=64):
    h, w = frame.shape[:2]
    if not (0 <= x < w and 0 <= y < h):
        raise ValueError("El clic quedó fuera de la ventana.")
    a = min(max(0, x - ancho // 2), max(0, w - ancho))
    b = min(max(0, y - alto // 2), max(0, h - alto))
    return frame[b:b + alto, a:a + ancho].copy(), (x - a, y - b)


def comparar(parche, plantilla):
    # El tono permite diferenciar controles con bordes parecidos.
    linea = cv.matchTemplate(gradiente(parche), gradiente(plantilla), cv.TM_CCOEFF_NORMED)
    color = cv.mean(cv.absdiff(parche, plantilla))[:3]
    return float(linea[0, 0]), sum(color) / 3


def sin_detalle(plantilla):
    return cv.cvtColor(plantilla, cv.COLOR_BGR2GRAY).std() < 5


def localizar(frame, plantilla, punto, escalas=ESCALAS, cancelar=lambda: None):
    """Exige un máximo inequívoco. Conserva la posición del clic dentro del recorte."""
    alto, ancho = frame.shape[:2]
    h, w = plantilla.shape[:2]
    if sin_detalle(plantilla):
        raise ValueError("Zona sin detalle. Graba sobre texto o un icono reconocible.")
    fondo = gris(frame).get()
    candidatos = []
    for escala in escalas:
        cancelar()
        tw, th = round(w * escala), round(h * escala)
        if tw > ancho or th > alto or min(tw, th) < 7:
            continue
        interp = cv.INTER_AREA if escala < 1 else cv.INTER_CUBIC
        ref = cv.resize(plantilla, (tw, th), interpolation=interp) if escala != 1 else plantilla
        mapa = cv.matchTemplate(fondo, cv.cvtColor(ref, cv.COLOR_BGR2GRAY), cv.TM_CCOEFF_NORMED)
        for _ in range(3):
            _, score, _, (x, y) = cv.minMaxLoc(mapa)
            if score < .80:
                break
            mapa[max(0, y-th//3):y+th//3+1, max(0, x-tw//3):x+tw//3+1] = -1
            bordes, error = comparar(frame[y:y+th, x:x+tw], ref)
            valor = .72 * score + .28 * bordes
            if bordes >= .69 and error < 32 and valor >= .84:
                px = x + min(tw - 1, round(punto[0] * tw / w))
                py = y + min(th - 1, round(punto[1] * th / h))
                candidatos.append(Marca(x, y, tw, th, valor, (px, py)))
    if not candidatos:
        return None
    mejor = max(candidatos, key=lambda c: c.valor)
    for otro in candidatos:
        if mejor.valor - otro.valor < .055 and max(
                abs(a-b) for a, b in zip(mejor.punto, otro.punto)) > max(6, mejor.h // 3):
            raise Ambiguo("Hay dos controles parecidos. Deja solo uno visible o vuelve a grabar.")
    return mejor


def radio_marcado(frame, marca):
    x, y = marca.punto
    centro = frame[y-2:y+3, x-2:x+3].astype(float)
    # El radio marcado en los dos recortes del portal tiene el centro azul.
    return (centro[:, :, 0] - centro[:, :, 2]).mean() > 65


def misma_zona(antes, ahora, punto):
    if antes.shape != ahora.shape:
        return False
    a = recorte(antes, *punto, 90, 44)[0]
    b = recorte(ahora, *punto, 90, 44)[0]
    delta = cv.absdiff(a, b)
    return delta.mean() < 7 and (delta.max(axis=2) > 45).mean() < .055
