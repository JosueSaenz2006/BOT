"""Detección de controles mediante las operaciones de clase y correlación normalizada."""
import os
from dataclasses import dataclass
from pathlib import Path
import time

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
                        umbral_corr=0.78, umbral_final=0.82, max_resultados=45,
                        max_por_plantilla=15, cancelar=lambda: None, tiempo_max=None):
    """Escanea múltiples plantillas e instancias por niveles de escala con límite de tiempo opcional."""
    if not entradas_catalogo:
        return []
    alto, ancho = frame.shape[:2]
    fondo = gris(frame).get()
    limite_t = (time.monotonic() + float(tiempo_max)) if tiempo_max else None
    nivel1 = tuple(s for s in escalas if s == 1.0)
    nivel2 = tuple(s for s in escalas if s in (0.9, 1.1))
    nivel3 = tuple(s for s in escalas if s not in (1.0, 0.9, 1.1))
    niveles = tuple((g, idx > 0) for idx, g in enumerate((nivel1, nivel2, nivel3)) if g)

    validos = []
    for item in entradas_catalogo:
        cancelar()
        plantilla_bgr = item[5]
        if plantilla_bgr is None or sin_detalle(plantilla_bgr):
            continue
        validos.append(item)

    candidatos_por_item = [[] for _ in validos]
    agotado = False
    for grupo, permitir_salida in niveles:
        if agotado:
            break
        for idx_item, item in enumerate(validos):
            cancelar()
            if limite_t is not None and time.monotonic() >= limite_t:
                agotado = True
                break
            if permitir_salida and any(c[0] >= 0.88 for c in candidatos_por_item[idx_item]):
                continue
            _, _, _, _, _, plantilla_bgr, punto_rel = item
            h, w = plantilla_bgr.shape[:2]
            for escala in grupo:
                cancelar()
                if limite_t is not None and time.monotonic() >= limite_t:
                    agotado = True
                    break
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
                        candidatos_por_item[idx_item].append((valor, bordes, error, (px, py), (x, y, tw, th)))
            if agotado:
                break

    hallazgos = []
    for item, candidatos_item in zip(validos, candidatos_por_item):
        if not candidatos_item:
            continue
        id_plantilla, nombre, origen, tipo_paso, siguiente_paso, _, _ = item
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


def recortar_solo_pagina(frame, rect_frame, rect_cliente=None, caja_norm=None):
    """Recorta únicamente el área de contenido de la página web (sin barra de tareas ni barra de Chrome)."""
    h, w = frame.shape[:2]
    if caja_norm and len(caja_norm) == 4:
        try:
            x1, y1, x2, y2 = (int(v) for v in caja_norm)
            px0 = max(0, min(w - 1, round(min(x1, x2) * w / 1000)))
            py0 = max(0, min(h - 1, round(min(y1, y2) * h / 1000)))
            px1 = max(px0 + 1, min(w, round(max(x1, x2) * w / 1000)))
            py1 = max(py0 + 1, min(h, round(max(y1, y2) * h / 1000)))
            if (px1 - px0) >= 80 and (py1 - py0) >= 80:
                return frame[py0:py1, px0:px1].copy()
        except (TypeError, ValueError):
            pass

    rec = frame
    if rect_cliente is not None and rect_frame is not None:
        fx, fy = rect_frame[0], rect_frame[1]
        cx, cy, cw, ch = rect_cliente
        x0 = max(0, cx - fx)
        y0 = max(0, cy - fy)
        x1 = min(w, x0 + cw)
        y1 = min(h, y0 + ch)
        if (x1 - x0) >= 120 and (y1 - y0) >= 120:
            rec = frame[y0:y1, x0:x1]

    rh, rw = rec.shape[:2]
    tope = min(220, rh // 3)
    if tope > 60 and rw >= 200:
        # Detectar transición entre barra superior oscura/gris de Chrome/Edge y el contenido claro de la página.
        banda = cv.cvtColor(rec[:tope, rw // 5: (rw * 4) // 5], cv.COLOR_BGR2GRAY)
        medias = banda.mean(axis=1)
        corte_y = 0
        for y in range(48, tope - 6):
            if medias[y - 12:y].mean() < 115.0 and medias[y + 1:y + 6].mean() > 165.0:
                corte_y = y + 1
        if corte_y >= 48 and (rh - corte_y) >= 120:
            rec = rec[corte_y:, :]
    return rec.copy()


def unir_capturas_vertical(capturas):
    """Une verticalmente varias capturas con solapamiento para formar una captura completa de la página."""
    validas = [img for img in (capturas or ()) if img is not None and img.ndim == 3 and img.shape[0] > 20]
    if not validas:
        raise ValueError("No hay capturas válidas para unir.")
    resultado = validas[0].copy()
    anterior = validas[0]
    for siguiente in validas[1:]:
        if siguiente.shape[1] != anterior.shape[1]:
            escala_w = anterior.shape[1]
            nh = max(1, round(siguiente.shape[0] * escala_w / max(1, siguiente.shape[1])))
            siguiente = cv.resize(siguiente, (escala_w, nh), interpolation=cv.INTER_AREA)
        ah, aw = anterior.shape[:2]
        sh, sw = siguiente.shape[:2]
        # Usar la franja central-derecha para no confundirse con menús laterales fijos ni scrollbar.
        cx0, cx1 = int(aw * 0.28), max(int(aw * 0.28) + 40, int(aw * 0.92))
        cx1 = min(aw, cx1)
        if ah == sh and float(cv.absdiff(anterior[:, cx0:cx1], siguiente[:, cx0:cx1]).mean()) < 1.5:
            continue
        h_banda = min(90, max(24, ah // 5))
        margen_inf = min(20, max(4, ah // 25))
        y_ini = max(0, ah - h_banda - margen_inf)
        parche = cv.cvtColor(anterior[y_ini:y_ini + h_banda, cx0:cx1], cv.COLOR_BGR2GRAY)
        objetivo = cv.cvtColor(siguiente[:, cx0:cx1], cv.COLOR_BGR2GRAY)
        unido = False
        if parche.shape[0] < objetivo.shape[0] and float(parche.std()) >= 3.0:
            mapa = cv.matchTemplate(objetivo, parche, cv.TM_CCOEFF_NORMED)
            _, score, _, (_, match_y) = cv.minMaxLoc(mapa)
            y_nuevo = match_y + h_banda + margen_inf
            if score >= 0.86 and 0 < y_nuevo < sh - 8:
                resultado = np.vstack([resultado, siguiente[y_nuevo:]])
                unido = True
        if not unido:
            sep = np.full((2, aw, 3), (180, 180, 180), dtype=np.uint8)
            resultado = np.vstack([resultado, sep, siguiente])
        anterior = siguiente
    return resultado
