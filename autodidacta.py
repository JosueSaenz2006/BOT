"""Descubrimiento dinámico en tiempo de ejecución de flujos, plantillas y radar visual OpenCV."""
import base64
import hashlib
import json

import cv2 as cv
import numpy as np

import asistente
import rutinas as r
import skills as sk
import vision

ESQUEMA_SKILL_AUTO = {
    "type": "object",
    "additionalProperties": False,
    "required": ["nombre", "descripcion", "palabras_clave", "rutina", "instrucciones"],
    "properties": {
        "nombre": {"type": "string"},
        "descripcion": {"type": "string"},
        "palabras_clave": {"type": "string"},
        "rutina": {"type": "string"},
        "instrucciones": {"type": "string"},
    },
}

REGLAS_SKILL_AUTO = """Eres un ingeniero de automatización visual para Vision Bot en Windows.
Analiza de manera autónoma el mosaico visual de controles (F1, F2, ...), el inventario de flujos
registrados y la captura opcional de pantalla. Devuelve ÚNICAMENTE el JSON del esquema solicitado.

Redacta un Skill reutilizable en español claro para `skills/*.md` que permita al agente de visión +
OpenCV ejecutar la tarea usando:
- detecciones_opencv (C1, C2, ...) mediante `control_opencv`,
- acciones: clic, doble_clic, clic_derecho, arrastrar, escribir, tecla, scroll, esperar, manual, fin,
- herramientas `usar_skill`: ver_flujos, probar_plantilla_opencv, guardar_skill_aprendido,
  preparar_carpeta, verificar_archivo, mover_archivo, copiar_archivo, adaptar_imagen_500, ejecutar_rutina.

Basate exclusivamente en los controles, nombres y flujos visibles en los datos recibidos.
Indica en `palabras_clave` términos separados por comas. En `rutina` pon el nombre exacto de la
rutina vinculada si aplica o cadena vacía."""


def _firma_imagen(img):
    h, w = img.shape[:2]
    digest = hashlib.sha1(img.tobytes()).hexdigest()[:16]
    return f"{w}x{h}:{digest}"


def construir_catalogo_visual(rutinas_disponibles, incluir_plantillas=True):
    """Reúne en tiempo de ejecución los recortes de las rutinas activas y de plantillas/."""
    por_firma = {}
    catalogo = []

    def registrar(img, nombre, punto, tipo_paso, aparicion=None):
        if img is None or img.ndim != 3:
            return
        h, w = img.shape[:2]
        if min(h, w) < 7 or max(h, w) > 600:
            return
        firma = _firma_imagen(img)
        if firma in por_firma:
            item = por_firma[firma]
            if aparicion is not None:
                item["apariciones"].append(aparicion)
            if item["tipo_paso"] == "plantilla" and tipo_paso != "plantilla":
                item["tipo_paso"] = tipo_paso
                item["nombre"] = nombre
                item["punto"] = punto
            return
        px = max(0, min(w - 1, int(punto[0])))
        py = max(0, min(h - 1, int(punto[1])))
        item = {
            "id": f"F{len(catalogo) + 1}",
            "firma": firma,
            "nombre": (nombre or f"Control {len(catalogo) + 1}").strip()[:80],
            "imagen": img,
            "punto": (px, py),
            "tipo_paso": tipo_paso,
            "apariciones": [aparicion] if aparicion is not None else [],
        }
        por_firma[firma] = item
        catalogo.append(item)

    for rut in rutinas_disponibles or ():
        pasos = getattr(rut, "pasos", ())
        total = len(pasos)
        for idx, p in enumerate(pasos):
            if p.imagen is None:
                continue
            siguiente = f"{pasos[idx + 1].nombre} ({pasos[idx + 1].tipo})" if idx + 1 < total else "fin"
            aparicion = {
                "rutina": rut.nombre,
                "paso": idx + 1,
                "total": total,
                "tipo": p.tipo,
                "siguiente": siguiente,
            }
            registrar(p.imagen, p.nombre, p.punto, p.tipo, aparicion)

    if incluir_plantillas and r.RECURSOS.is_dir():
        for ruta in sorted(r.RECURSOS.glob("*.png"), key=lambda p: p.name.casefold()):
            try:
                if ruta.is_symlink() or not ruta.is_file() or ruta.stat().st_size > 2_000_000:
                    continue
                img = cv.imdecode(np.frombuffer(ruta.read_bytes(), np.uint8), cv.IMREAD_COLOR)
            except (OSError, cv.error):
                continue
            if img is None:
                continue
            h, w = img.shape[:2]
            if min(h, w) < 7 or max(h, w) > 600:
                continue
            registrar(
                img,
                ruta.stem,
                (w // 2, h // 2),
                "plantilla",
                {
                    "rutina": "plantillas/",
                    "paso": 0,
                    "total": 0,
                    "tipo": "plantilla",
                    "siguiente": "",
                },
            )
    return catalogo


def _etiqueta_origen(item):
    if not item["apariciones"]:
        return "sin rutina"
    ap = item["apariciones"][0]
    if ap["paso"]:
        return f"{ap['rutina']} [{ap['paso']}/{ap['total']}]"
    return ap["rutina"]


def escanear_pantalla_catalogo(frame, catalogo, cancelar=lambda: None):
    """Adapta el catálogo visual al escáner OpenCV multiescala + Sobel."""
    entradas = []
    for item in catalogo:
        siguiente = item["apariciones"][0]["siguiente"] if item["apariciones"] else ""
        entradas.append((
            item["id"],
            item["nombre"],
            _etiqueta_origen(item),
            item["tipo_paso"],
            siguiente,
            item["imagen"],
            item["punto"],
        ))
    return vision.escanear_candidatos(frame, entradas, cancelar=cancelar)


def detecciones_json(detecciones, ancho, alto):
    """Serializa las detecciones de OpenCV en coordenadas normalizadas 0..1000."""
    ax = max(1, ancho - 1)
    ay = max(1, alto - 1)
    salida = []
    for d in detecciones:
        x, y, tw, th = d.caja
        salida.append({
            "id": d.id_control,
            "plantilla": d.id_plantilla,
            "nombre": d.nombre[:60],
            "origen": d.origen[:60],
            "tipo_paso": d.tipo_paso,
            "siguiente_paso": d.siguiente_paso[:60],
            "x": round(d.punto[0] * 1000 / ax),
            "y": round(d.punto[1] * 1000 / ay),
            "caja": [
                round(x * 1000 / ax),
                round(y * 1000 / ay),
                round((x + tw) * 1000 / ax),
                round((y + th) * 1000 / ay),
            ],
            "score_opencv": round(d.valor, 3),
            "bordes_sobel": round(d.bordes, 3),
            "error_color": round(d.error_color, 1),
        })
    return salida


def inventario_flujos(rutinas_disponibles, catalogo):
    """Resume dinámicamente las rutinas disponibles enlazando cada paso visual a su ID F1..Fn."""
    mapa_firmas = {item["firma"]: item["id"] for item in catalogo}
    resumen = []
    for rut in rutinas_disponibles or ():
        pasos_info = []
        for idx, p in enumerate(getattr(rut, "pasos", ()), 1):
            fila = {
                "indice": idx,
                "tipo": p.tipo,
                "nombre": p.nombre[:70],
                "espera": p.espera,
            }
            if p.imagen is not None:
                fila["id_imagen"] = mapa_firmas.get(_firma_imagen(p.imagen), "")
            if p.tipo == "tecla":
                fila["tecla"] = p.tecla
            pasos_info.append(fila)
        resumen.append({
            "nombre": rut.nombre,
            "objetivo": (rut.objetivo or "")[:180],
            "total_pasos": len(pasos_info),
            "pasos": pasos_info,
        })
    return resumen


def anotar_captura(frame, detecciones):
    """Dibuja cajas cian, objetivo y etiqueta Cx/score sobre una copia para enviar a Colab."""
    copia = frame.copy()
    cian = (197, 225, 84)  # #54e1c5 en BGR
    oscuro = (25, 16, 11)
    for d in detecciones:
        x, y, tw, th = d.caja
        cv.rectangle(copia, (x, y), (x + tw, y + th), cian, 2)
        px, py = d.punto
        cv.circle(copia, (px, py), 6, oscuro, 3)
        cv.circle(copia, (px, py), 5, cian, 1)
        etiqueta = f"{d.id_control} {d.valor:.2f}"
        (lw, lh), base = cv.getTextSize(etiqueta, cv.FONT_HERSHEY_SIMPLEX, 0.45, 1)
        ly = y - 4 if y >= lh + 10 else min(copia.shape[0] - 4, y + th + lh + 6)
        lx = max(2, min(copia.shape[1] - lw - 8, x))
        cv.rectangle(copia, (lx, ly - lh - 4), (lx + lw + 6, ly + base + 2), oscuro, -1)
        cv.putText(copia, etiqueta, (lx + 3, ly - 1), cv.FONT_HERSHEY_SIMPLEX, 0.45, cian, 1, cv.LINE_AA)
    return copia


def mosaico_flujos(catalogo, filtro_rutina="", max_items=36):
    """Crea una hoja de contacto visual 4 columnas con los controles y su punto de clic."""
    filtro = (filtro_rutina or "").strip().casefold()
    if filtro:
        items = [
            it for it in catalogo
            if filtro in it["nombre"].casefold()
            or any(filtro in ap["rutina"].casefold() for ap in it["apariciones"])
        ]
    else:
        items = list(catalogo)
    items = items[:max_items]
    if not items:
        return None
    cols = min(4, len(items))
    rows = (len(items) + cols - 1) // cols
    cell_w, cell_h = 240, 126
    fondo = (25, 16, 11)
    borde = (72, 52, 38)
    cian = (197, 225, 84)
    texto = (255, 245, 239)
    suave = (200, 177, 161)

    lienzo = np.full((rows * cell_h, cols * cell_w, 3), fondo, dtype=np.uint8)
    for idx, item in enumerate(items):
        row = idx // cols
        col = idx % cols
        ox, oy = col * cell_w, row * cell_h
        cv.rectangle(lienzo, (ox + 3, oy + 3), (ox + cell_w - 4, oy + cell_h - 4), borde, 1)
        titulo = f"{item['id']} · {item['nombre'][:22]}"
        cv.putText(lienzo, titulo, (ox + 10, oy + 20), cv.FONT_HERSHEY_SIMPLEX, 0.44, cian, 1, cv.LINE_AA)
        ih, iw = item["imagen"].shape[:2]
        sub = f"{_etiqueta_origen(item)[:24]} {iw}x{ih}"
        cv.putText(lienzo, sub, (ox + 10, oy + 35), cv.FONT_HERSHEY_SIMPLEX, 0.36, suave, 1, cv.LINE_AA)

        escala = min(216 / iw, 76 / ih, 2.0)
        tw, th = max(1, round(iw * escala)), max(1, round(ih * escala))
        interp = cv.INTER_AREA if escala < 1 else cv.INTER_CUBIC
        thumb = cv.resize(item["imagen"], (tw, th), interpolation=interp)
        px_dest = ox + (cell_w - tw) // 2
        py_dest = oy + 44 + (76 - th) // 2
        lienzo[py_dest:py_dest + th, px_dest:px_dest + tw] = thumb
        cx = px_dest + min(tw - 1, round(item["punto"][0] * tw / iw))
        cy = py_dest + min(th - 1, round(item["punto"][1] * th / ih))
        cv.circle(lienzo, (cx, cy), 6, fondo, 2)
        cv.circle(lienzo, (cx, cy), 5, cian, 1)
        cv.line(lienzo, (cx - 8, cy), (cx + 8, cy), cian, 1)
        cv.line(lienzo, (cx, cy - 8), (cx, cy + 8), cian, 1)
    return lienzo


def apilar_imagenes(principal, secundaria):
    """Une verticalmente dos capturas cuando el servidor solo admite una imagen por turno."""
    pw = principal.shape[1]
    sh, sw = secundaria.shape[:2]
    nh = max(1, round(sh * pw / max(1, sw)))
    interp = cv.INTER_AREA if pw < sw else cv.INTER_CUBIC
    sec_fit = cv.resize(secundaria, (pw, nh), interpolation=interp)
    separador = np.full((4, pw, 3), (197, 225, 84), dtype=np.uint8)
    return np.vstack([principal, separador, sec_fit])


def _codificar_data_url(frame, max_dim=1400):
    h, w = frame.shape[:2]
    escala = min(1.0, max_dim / max(h, w))
    img = cv.resize(frame, None, fx=escala, fy=escala, interpolation=cv.INTER_AREA) if escala < 1 else frame
    ok, buf = cv.imencode(".jpg", img, [int(cv.IMWRITE_JPEG_QUALITY), 88])
    if not ok:
        raise ValueError("No se pudo codificar la imagen para Colab.")
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


def generar_skill_autodidacta(modelo, rutinas_disponibles, instruccion="", captura=None,
                              cancelar=lambda: None, detener=None):
    """Pide al modelo visual de Colab que analice los flujos e imágenes y redacte un Skill .md."""
    catalogo = construir_catalogo_visual(rutinas_disponibles)
    mosaico = mosaico_flujos(catalogo, max_items=36)
    inv = inventario_flujos(rutinas_disponibles, catalogo)

    carga = {
        "instruccion_usuario": (instruccion or "Analiza mis flujos e imágenes y redacta un Skill reutilizable.").strip(),
        "total_plantillas": len(catalogo),
        "flujos_registrados": inv,
    }
    contenido = [{"type": "text", "text": json.dumps(carga, ensure_ascii=False)}]
    imagenes = []
    if mosaico is not None:
        imagenes.append(mosaico)
    if captura is not None:
        imagenes.append(captura)
    for img in imagenes:
        contenido.append({"type": "image_url", "image_url": {"url": _codificar_data_url(img)}})

    with asistente.turno(cancelar):
        servidor = asistente._estado(preferido=modelo or None)
        if not servidor.vision:
            raise RuntimeError("El modelo activo en Colab no tiene visión habilitada.")
        payload = {
            "model": servidor.modelo,
            "stream": True,
            "max_tokens": 4096,
            "temperature": .35,
            "top_p": .85,
            "top_k": 20,
            "min_p": 0.,
            "presence_penalty": .6,
            "thinking_budget_tokens": 0,
            "chat_template_kwargs": {
                "enable_thinking": False,
                "reasoning_effort": "none",
                "preserve_thinking": False,
            },
            "messages": [
                {"role": "system", "content": REGLAS_SKILL_AUTO},
                {"role": "user", "content": contenido},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "skill_auto", "strict": True, "schema": ESQUEMA_SKILL_AUTO},
            },
        }
        try:
            with asistente.conexion("/v1/chat/completions", payload, detener) as resp:
                texto = asistente.stream(resp, cancelar)
        except RuntimeError as exc:
            if len(imagenes) >= 2 and any(code in str(exc) for code in ("HTTP 400", "HTTP 422", "HTTP 500")):
                combinada = apilar_imagenes(imagenes[0], imagenes[1])
                payload["messages"][1]["content"] = [
                    contenido[0],
                    {"type": "image_url", "image_url": {"url": _codificar_data_url(combinada)}},
                ]
                with asistente.conexion("/v1/chat/completions", payload, detener) as resp:
                    texto = asistente.stream(resp, cancelar)
            else:
                raise

    datos = json.loads(texto)
    nombre = str(datos.get("nombre") or "Skill autodidacta").strip()[:80]
    descripcion = str(datos.get("descripcion") or "").strip()[:300]
    claves = [c.strip() for c in str(datos.get("palabras_clave") or "").split(",") if c.strip()]
    rutina_nom = str(datos.get("rutina") or "").strip()[:80]
    instrucciones = str(datos.get("instrucciones") or "").strip()
    if not instrucciones:
        raise ValueError("El modelo no generó instrucciones válidas para el Skill.")
    return sk.Skill(
        slug=sk.slug_seguro(nombre),
        nombre=nombre,
        descripcion=descripcion,
        palabras_clave=claves,
        instrucciones=instrucciones,
        activo=True,
        rutina=rutina_nom,
        archivo=None,
    )
