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


@dataclass(frozen=True)
class DeteccionOpenCV:
    id_control: str
    id_plantilla: str
    nombre: str
    origen: str
    tipo_paso: str
    siguiente_paso: str
    punto: tuple[int, int]
    caja: tuple[int, int, int, int]
    valor: float
    bordes: float
    error_color: float


def escanear_candidatos(frame, entradas_catalogo, escalas=(1.0, 0.9, 1.1, 0.8, 1.25),
                        umbral_corr=0.78, umbral_final=0.82, max_resultados=32,
                        max_por_plantilla=6, cancelar=lambda: None):
    """Escanea múltiples plantillas e instancias con correlación multiescala, Sobel y color."""
    if not entradas_catalogo:
        return []
    alto, ancho = frame.shape[:2]
    fondo = gris(frame).get()
    hallazgos = []
    primarias = tuple(s for s in escalas if s in (1.0, 0.9, 1.1))
    secundarias = tuple(s for s in escalas if s not in (1.0, 0.9, 1.1))
    for item in entradas_catalogo:
        cancelar()
        id_plantilla, nombre, origen, tipo_paso, siguiente_paso, plantilla_bgr, punto_rel = item
        if plantilla_bgr is None or sin_detalle(plantilla_bgr):
            continue
        h, w = plantilla_bgr.shape[:2]
        candidatos_item = []
        for grupo, permitir_salida in ((primarias, False), (secundarias, True)):
            if permitir_salida and any(c[0] >= 0.90 for c in candidatos_item):
                break
            for escala in grupo:
                cancelar()
                tw, th = round(w * escala), round(h * escala)
                if tw > ancho or th > alto or min(tw, th) < 7:
                    continue
                interp = cv.INTER_AREA if escala < 1 else cv.INTER_CUBIC
                ref = cv.resize(plantilla_bgr, (tw, th), interpolation=interp) if escala != 1 else plantilla_bgr
                mapa = cv.matchTemplate(fondo, cv.cvtColor(ref, cv.COLOR_BGR2GRAY), cv.TM_CCOEFF_NORMED)
                rx, ry = max(14, tw // 2), max(14, th // 2)
                for _ in range(max_por_plantilla):
                    _, score, _, (x, y) = cv.minMaxLoc(mapa)
                    if score < umbral_corr:
                        break
                    mapa[max(0, y - ry):min(mapa.shape[0], y + ry + 1),
                         max(0, x - rx):min(mapa.shape[1], x + rx + 1)] = -1
                    bordes, error = comparar(frame[y:y+th, x:x+tw], ref)
                    valor = .72 * score + .28 * bordes
                    if bordes >= .66 and error < 34 and valor >= umbral_final:
                        px = x + min(tw - 1, round(punto_rel[0] * tw / w))
                        py = y + min(th - 1, round(punto_rel[1] * th / h))
                        candidatos_item.append((valor, bordes, error, (px, py), (x, y, tw, th)))
        candidatos_item.sort(key=lambda t: -t[0])
        aceptados_item = []
        for valor, bordes, error, pt, caja in candidatos_item:
            if any(max(abs(pt[0] - prev[3][0]), abs(pt[1] - prev[3][1])) <= 14 for prev in aceptados_item):
                continue
            aceptados_item.append((valor, bordes, error, pt, caja))
            hallazgos.append((valor, id_plantilla, nombre, origen, tipo_paso, siguiente_paso, pt, caja, bordes, error))
            if len(aceptados_item) >= max_por_plantilla:
                break
    hallazgos.sort(key=lambda t: -t[0])
    seleccion = []
    for valor, id_plantilla, nombre, origen, tipo_paso, siguiente_paso, pt, caja, bordes, error in hallazgos:
        if any(max(abs(pt[0] - d.punto[0]), abs(pt[1] - d.punto[1])) <= 14 for d in seleccion):
            continue
        seleccion.append(DeteccionOpenCV(
            id_control=f"C{len(seleccion) + 1}",
            id_plantilla=id_plantilla,
            nombre=nombre,
            origen=origen,
            tipo_paso=tipo_paso,
            siguiente_paso=siguiente_paso,
            punto=pt,
            caja=caja,
            valor=float(valor),
            bordes=float(bordes),
            error_color=float(error),
        ))
        if len(seleccion) >= max_resultados:
            break
    return seleccion


def analizar_punto_opencv(frame, punto):
    """Evalúa gradiente Sobel local y ajusta a bordes cercanos si el punto cayó en fondo plano."""
    h, w = frame.shape[:2]
    x = max(0, min(w - 1, int(punto[0])))
    y = max(0, min(h - 1, int(punto[1])))
    zona, (ox, oy) = recorte(frame, x, y, 84, 44)
    zh, zw = zona.shape[:2]
    g = gradiente(zona)
    gris_zona = cv.cvtColor(zona, cv.COLOR_BGR2GRAY)
    gris_std = float(gris_zona.std())
    x0, x1 = max(0, ox - 9), min(zw, ox + 9)
    y0, y1 = max(0, oy - 9), min(zh, oy + 9)
    nucleo_std = float(gris_zona[y0:y1, x0:x1].std()) if x1 > x0 and y1 > y0 else gris_std
    nx, ny = x, y
    if nucleo_std < 5.0 and float(g.max()) > 35.0:
        yy, xx = np.mgrid[0:zh, 0:zw]
        dist = np.hypot(xx - ox, yy - oy)
        pesos = np.where((dist <= 20.0) & (g > 25), g.astype(float), 0.0)
        suma = float(pesos.sum())
        if suma > 0:
            cx = float((xx * pesos).sum() / suma)
            cy = float((yy * pesos).sum() / suma)
            nx = max(0, min(w - 1, x + round(cx - ox)))
            ny = max(0, min(h - 1, y + round(cy - oy)))
    return {
        "punto": (nx, ny),
        "ajustado": (nx, ny) != (x, y),
        "std_gris": round(gris_std, 2),
        "sobel_medio": round(float(g.mean()), 2),
    }


def detectar_sugerencia_amarilla(frame, punto_campo):
    """Detecta el recuadro amarillo de autocompletado justo debajo del campo de RUC."""
    if frame is None or frame.ndim != 3:
        return None
    h, w = frame.shape[:2]
    px, py = int(punto_campo[0]), int(punto_campo[1])
    x0 = max(0, px - 420)
    x1 = min(w, px + 620)
    y0 = max(0, py + 8)
    y1 = min(h, py + 195)
    if x1 - x0 < 110 or y1 - y0 < 18:
        return None

    roi = frame[y0:y1, x0:x1]
    b = roi[:, :, 0].astype(np.int16)
    g = roi[:, :, 1].astype(np.int16)
    r_ch = roi[:, :, 2].astype(np.int16)
    mascara = (
        (r_ch >= 210)
        & (g >= 190)
        & (b >= 80)
        & (b <= 220)
        & ((r_ch - b) >= 26)
        & ((g - b) >= 16)
    ).astype(np.uint8) * 255
    kernel = np.ones((7, 15), np.uint8)
    mascara = cv.morphologyEx(mascara, cv.MORPH_CLOSE, kernel)

    contornos, _ = cv.findContours(mascara, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)
    gris_roi = cv.cvtColor(roi, cv.COLOR_BGR2GRAY)
    candidatos = []
    for cnt in contornos:
        bx, by, bw, bh = cv.boundingRect(cnt)
        if bw < 110 or not (18 <= bh <= 145):
            continue
        parche = (
            gris_roi[by + 3:by + bh - 3, bx + 3:bx + bw - 3]
            if bh > 8 and bw > 8 else gris_roi[by:by + bh, bx:bx + bw]
        )
        if float(parche.std()) < 6.0:
            continue
        candidatos.append((by, -(bw * bh), bx, bw, bh))
    if not candidatos:
        return None
    candidatos.sort()
    by, _, bx, bw, bh = candidatos[0]
    cx = x0 + bx + min(bw // 3, 140)
    cy = y0 + by + bh // 2
    return (max(0, min(w - 1, cx)), max(0, min(h - 1, cy)))
