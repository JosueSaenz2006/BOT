"""Sistema de Skills editables, análisis de rutas C:\\..., herramientas locales y progresión automática."""
from dataclasses import dataclass, field
from datetime import datetime
import json
from pathlib import Path
import re
import shutil

import recortes
import rutinas as r

SKILLS_DIR = r.BASE / "skills"
PLANTILLA_ARCHIVO = r.BASE / "PLANTILLA_SKILL.md"
PROGRESO_ARCHIVO = r.DATOS / "agente_progreso.json"
ESCALONES = (20, 40, 80, 150, 300, 600, 1000, 2000)
SKILL_RUC_SLUG = "ingreso-ruc-autocompletado"
BLOQUEADAS = ("c:\\windows", "c:\\program files", "c:\\program files (x86)", "c:\\$recycle.bin")
RESERVADOS_WINDOWS = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


@dataclass
class Skill:
    slug: str
    nombre: str
    descripcion: str
    palabras_clave: list[str] = field(default_factory=list)
    instrucciones: str = ""
    activo: bool = True
    rutina: str = ""
    archivo: Path | None = None

    def serializar(self):
        claves = ", ".join(c.strip() for c in self.palabras_clave if c.strip())
        encabezado = [
            "---",
            f"nombre: {self.nombre.strip()}",
            f"descripcion: {self.descripcion.strip()}",
            f"palabras_clave: {claves}",
            f"activo: {'true' if self.activo else 'false'}",
            f"rutina: {self.rutina.strip()}",
            "---",
            "",
        ]
        return "\n".join(encabezado) + self.instrucciones.strip() + "\n"


SKILLS_INICIALES = [
    Skill(
        slug="guardar-archivo",
        nombre="Guardar archivos en ruta (C:\\...)",
        descripcion="Guía al agente para guardar archivos en carpetas específicas como C:\\... desde Guardar como o moviéndolos.",
        palabras_clave=["guardar", "guardalo", "guarda", "descargar", "pdf", "archivo", "carpeta", "ruta", "c:", "d:", "exportar"],
        instrucciones=(
            "1. Antes de guardar en una ruta de destino (por ejemplo C:\\Carpeta\\archivo.pdf), usa `usar_skill` con "
            "`preparar_carpeta` para asegurar que la carpeta exista.\n"
            "2. En el diálogo «Guardar como» de Windows, haz clic en el cuadro «Nombre» o usa `tecla` con `alt+d` para la barra de ruta.\n"
            "3. Usa `escribir` con la ruta completa de destino (con `tecla: \"enter\"`) o pulsa `enter` para confirmar el guardado.\n"
            "4. Si el archivo se descargó automáticamente en otra carpeta, usa `usar_skill` con `mover_archivo` para llevarlo a la ruta pedida.\n"
            "5. Antes de devolver `fin`, llama a `usar_skill` con `verificar_archivo` para comprobar que el archivo existe y tiene peso > 0."
        ),
    ),
    Skill(
        slug="transformar-imagen-500",
        nombre="Adaptar imágenes a 500×500 y ≤ 1 MB",
        descripcion="Recorta y comprime imágenes PNG/JPG/WebP/BMP para que cumplan 500×500 píxeles y menos de 1 MB.",
        palabras_clave=["500", "1mb", "1 mb", "imagen", "foto", "recortar", "recorte", "transformar", "ana", "png", "jpg"],
        instrucciones=(
            "1. Si el usuario indica una imagen local de origen y una ruta destino (o pide adaptarla a 500×500 y ≤ 1 MB), "
            "usa `usar_skill` con `adaptar_imagen_500` pasando `origen`, `destino` y `modo` («500 × 500», «Libre» o «Completa»).\n"
            "2. Luego verifica con `verificar_archivo` y confirma dimensiones y peso en el motivo final."
        ),
    ),
    Skill(
        slug="navegacion-windows",
        nombre="Control de Windows, ventanas y arrastre",
        descripcion="Permite operar fuera del navegador: Explorador de archivos, Escritorio, menús contextuales y arrastrar archivos.",
        palabras_clave=["escritorio", "explorador", "ventana", "carpeta", "arrastrar", "mover", "subir", "doble clic", "clic derecho", "fuera"],
        instrucciones=(
            "1. Usa `doble_clic` para abrir carpetas o archivos en el Explorador o Escritorio.\n"
            "2. Usa `clic_derecho` cuando necesites opciones del menú contextual.\n"
            "3. Usa `arrastrar` con origen `(x, y)` y destino `(x2, y2)` para arrastrar un archivo de una ventana o carpeta hacia un navegador u otra carpeta.\n"
            "4. Si un control no es visible todavía, usa `scroll` (negativo baja, positivo sube) o `esperar` si la pantalla está cargando.\n"
            "5. Nunca hagas clic sobre la barra compacta de Vision Bot."
        ),
    ),
    Skill(
        slug="autoaprendizaje",
        nombre="Tareas largas y aprendizaje progresivo",
        descripcion="Divide objetivos largos (20, 30 o más pasos) en subetapas verificables y evita repetir clics inútiles.",
        palabras_clave=["pasos", "automatico", "automático", "largo", "todo", "completo", "proceso", "saca", "extrae"],
        instrucciones=(
            "1. Avanza paso a paso comprobando en cada captura el efecto real de la acción anterior.\n"
            "2. Si un clic no produjo cambios en la pantalla, NO repitas el mismo punto: prueba `scroll`, `tecla`, un control distinto o `esperar`.\n"
            "3. Aprovecha `usar_skill` (`ejecutar_rutina`, `preparar_carpeta`, `mover_archivo`, `verificar_archivo`) para ahorrar pasos visuales."
        ),
    ),
]


def plantilla_base_texto():
    """Devuelve un cuerpo base listo para rellenar en el editor de Skills."""
    return (
        "## Objetivo\n"
        "Describe qué debe lograr el agente (qué abrir, buscar, extraer o guardar en C:\\...).\n\n"
        "## Inspección inicial (OpenCV + visión)\n"
        "1. Si necesitas revisar qué controles o secuencias existen, llama a `usar_skill` con `ver_flujos`.\n"
        "2. Revisa `detecciones_opencv` (`C1`, `C2`, ...); si un control coincide con el paso, usa `control_opencv` con su ID.\n"
        "3. Para comprobar un botón concreto del catálogo, usa `probar_plantilla_opencv` con `{\"id\": \"F1\"}`.\n\n"
        "## Pasos sugeridos\n"
        "1. Identifica el estado actual en la captura y ejecuta `clic` o `doble_clic`.\n"
        "2. Si hace falta ingresar un dato, usa `escribir` (con `tecla=\"enter\"` si aplica).\n"
        "3. Ante CAPTCHA, login o decisión humana, devuelve `manual` y continúa tras F8.\n"
        "4. Si debes guardar un archivo en `C:\\...`, usa `preparar_carpeta`, guarda y confirma con `verificar_archivo`.\n\n"
        "## Criterio para terminar (`fin`)\n"
        "- Verifica en pantalla (y con `verificar_archivo` si hay archivo) que la meta quedó cumplida.\n"
        "- Opcional: si descubriste un patrón reutilizable, guárdalo con `guardar_skill_aprendido`."
    )


def slug_seguro(texto):
    limpio = re.sub(r"[^a-z0-9-]+", "-", r.clave(texto)).strip("-")[:48]
    return limpio or "skill"


def directorio_skills():
    return r.directorio(SKILLS_DIR)


def asegurar_skills_base():
    carpeta = directorio_skills()
    for sk in SKILLS_INICIALES:
        ruta = carpeta / f"{sk.slug}.md"
        if not ruta.exists():
            r.escribir(ruta, sk.serializar().encode("utf-8"))


def parsear_skill(ruta):
    texto = ruta.read_text(encoding="utf-8-sig")
    meta = {}
    cuerpo = texto
    if texto.startswith("---"):
        partes = texto.split("---", 2)
        if len(partes) == 3:
            for linea in partes[1].splitlines():
                if ":" in linea:
                    k, v = linea.split(":", 1)
                    meta[k.strip().lower()] = v.strip()
            cuerpo = partes[2].strip()
    nombre = meta.get("nombre") or ruta.stem.replace("-", " ").title()
    descripcion = meta.get("descripcion", "")
    claves = [c.strip() for c in meta.get("palabras_clave", "").split(",") if c.strip()]
    activo = meta.get("activo", "true").lower() not in ("false", "0", "no")
    rutina = meta.get("rutina", "")
    return Skill(ruta.stem, nombre, descripcion, claves, cuerpo, activo, rutina, ruta)


def cargar_todos():
    asegurar_skills_base()
    carpeta = directorio_skills()
    lista = []
    for ruta in sorted(carpeta.glob("*.md"), key=lambda p: p.name.casefold()):
        if ruta.is_symlink():
            continue
        try:
            lista.append(parsear_skill(ruta))
        except (OSError, ValueError):
            continue
    return lista


def guardar_skill(skill):
    if not skill.nombre.strip():
        raise ValueError("El skill necesita un nombre.")
    if not skill.instrucciones.strip():
        raise ValueError("Escribe al menos una instrucción para el skill.")
    carpeta = directorio_skills()
    slug = slug_seguro(skill.slug or skill.nombre)
    ruta = skill.archivo if (skill.archivo and skill.archivo.resolve().parent == carpeta) else (carpeta / f"{slug}.md")
    if ruta.is_symlink() or ruta.resolve().parent != carpeta:
        raise ValueError("Ubicación de skill no válida.")
    skill.slug = ruta.stem
    skill.archivo = ruta
    r.escribir(ruta, skill.serializar().encode("utf-8"))
    return skill


def eliminar_skill(skill):
    carpeta = directorio_skills()
    if not skill.archivo or skill.archivo.resolve().parent != carpeta:
        raise ValueError("Solo puedes eliminar skills guardados dentro de skills/.")
    skill.archivo.unlink()


def normalizar_ruta_windows(texto):
    cruda = (texto or "").strip().strip("\"'.,;)")
    if not cruda:
        return ""
    m = re.match(r"^([A-Za-z]):[\\/]*(.*)$", cruda)
    if not m:
        return ""
    unidad = m.group(1).upper()
    resto = re.sub(r"[\\/]+", r"\\", m.group(2)).strip("\\")
    return f"{unidad}:\\{resto}" if resto else f"{unidad}:\\"


def validar_ruta_local(ruta_str, permitir_raiz=True):
    norm = normalizar_ruta_windows(ruta_str)
    if not norm:
        raise ValueError("Usa una ruta local válida de Windows, por ejemplo C:\\Carpeta\\archivo.pdf.")
    baja = norm.lower().rstrip("\\")
    if any(baja == b or baja.startswith(b + "\\") for b in BLOQUEADAS):
        raise ValueError(f"Por seguridad no se permite escribir dentro de {norm}.")
    p = Path(norm)
    if not permitir_raiz and str(p) == f"{p.drive}\\":
        raise ValueError("Indica una carpeta o archivo dentro de la unidad (ej. C:\\Reportes\\salida.pdf).")
    return p


def extraer_rutas(texto):
    """Encuentra rutas tipo C:\\..., C:/..., C://... o entre comillas dentro de una instrucción."""
    encontradas = []
    patron = re.compile(r'"([A-Za-z]:[\\/][^"]+)"|\'([A-Za-z]:[\\/][^\']+)\'|([A-Za-z]:[\\/]{1,2}[^\s,;\'"<>|]*)')
    for m in patron.finditer(texto or ""):
        bruta = m.group(1) or m.group(2) or m.group(3) or ""
        norm = normalizar_ruta_windows(bruta)
        if norm and norm not in encontradas:
            encontradas.append(norm)
    return encontradas


def _extraer_nombres_archivo(meta, nombres_ui=""):
    encontrados = []

    def agregar(crudo):
        limpio = (crudo or "").strip().strip("\"'.,;")
        if limpio and limpio not in encontrados:
            encontrados.append(limpio)

    if nombres_ui and nombres_ui.strip():
        for parte in re.split(r"[,;\r\n]+", nombres_ui):
            agregar(parte)

    patron = re.compile(
        r'(?:nombre|llamad[oa]|como)\s+["\']?([\w .()-]+\.[A-Za-z0-9]{2,5})["\']?',
        re.IGNORECASE,
    )
    for m in patron.finditer(meta or ""):
        agregar(m.group(1))
    return encontrados


def sanitizar_nombre_carpeta(nombre):
    """Limpia un nombre de subcarpeta para Windows evitando caracteres o nombres reservados."""
    texto = str(nombre or "").strip().strip("\"'")
    texto = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", texto)
    texto = re.sub(r"\s+", " ", texto).strip(" .")
    if not texto or texto in (".", ".."):
        return ""
    if texto.upper() in RESERVADOS_WINDOWS:
        texto += "_"
    return texto[:90]


def subcarpeta_en_contexto(contexto, subcarpeta="", ruta="", crear=True, activar=True):
    """Resuelve (y opcionalmente crea y activa) una carpeta o subcarpeta dentro de carpeta_base."""
    ctx = contexto if isinstance(contexto, dict) else {}
    base_raw = str(
        ctx.get("carpeta_base")
        or ctx.get("carpeta_destino")
        or ctx.get("destino")
        or ""
    ).strip()
    if base_raw:
        p_base = validar_ruta_local(base_raw, permitir_raiz=True)
        base = p_base.parent if p_base.suffix and not p_base.is_dir() else p_base
    else:
        base = Path.home() / "Downloads"

    ruta_str = str(ruta or "").strip()
    sub_str = str(subcarpeta or "").strip()
    norm_ruta = normalizar_ruta_windows(ruta_str) if ruta_str else ""

    if norm_ruta:
        p = validar_ruta_local(norm_ruta, permitir_raiz=True)
        carpeta = p.parent if p.suffix and not p.is_dir() else p
    else:
        relativo = sub_str or ruta_str
        if relativo:
            partes = [sanitizar_nombre_carpeta(p) for p in re.split(r"[\\/]+", relativo)]
            partes = [p for p in partes if p]
            if not partes:
                raise ValueError("El nombre de la subcarpeta no es válido para Windows.")
            carpeta = base
            for parte in partes:
                carpeta = carpeta / parte
        else:
            carpeta = base

    carpeta = validar_ruta_local(str(carpeta), permitir_raiz=True)
    if crear:
        carpeta.mkdir(parents=True, exist_ok=True)
    if activar and isinstance(contexto, dict):
        if not contexto.get("carpeta_base"):
            contexto["carpeta_base"] = str(base)
        contexto["carpeta_activa"] = str(carpeta)
    return carpeta


def sanitizar_nombre_archivo(nombre, extension_defecto=".pdf"):
    """Limpia caracteres inválidos para Windows y asegura una extensión válida."""
    texto = str(nombre or "").strip().strip("\"'")
    texto = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", texto)
    texto = re.sub(r"\s+", " ", texto).strip(" .")
    if not texto:
        return ""
    p = Path(texto)
    if not p.suffix and extension_defecto:
        ext = extension_defecto if extension_defecto.startswith(".") else f".{extension_defecto}"
        texto += ext
    return texto[:140]


def _extraer_ruc(texto):
    m = re.search(r"\b(\d{13})\b", texto or "")
    return m.group(1) if m else ""


def analizar_solicitud(meta, destino_ui="", nombres_ui=""):
    """Extrae ruta destino, carpeta, nombres esperados, origen, RUC e intención 500×500."""
    rutas = extraer_rutas(meta)
    destino = normalizar_ruta_windows(destino_ui) if destino_ui.strip() else ""
    origen = ""
    if not destino and rutas:
        # Si hay una ruta tras "guarda/guardalo/en/hacia", esa es el destino.
        m_dest = re.search(
            r"(?:gu[aá]rdal[oa]|guarda|guardar|destino|en)\s*:?\s*[\"']?([A-Za-z]:[\\/]{1,2}[^\s,;\'\"]+)",
            meta, re.IGNORECASE)
        if m_dest:
            destino = normalizar_ruta_windows(m_dest.group(1))
        else:
            destino = rutas[-1]
    for ruta in rutas:
        if ruta != destino and not origen:
            origen = ruta
    ruc = _extraer_ruc(meta)
    texto_k = r.clave(meta or "")
    quiere_500 = any(p in texto_k for p in ("500", "1mb", "1 mb", "recort", "transform"))

    carpeta_destino = ""
    nombres_archivos = _extraer_nombres_archivo(meta, nombres_ui)
    if destino:
        p_dest = Path(destino)
        if p_dest.suffix and not p_dest.is_dir():
            carpeta_destino = str(p_dest.parent)
            if p_dest.name not in nombres_archivos:
                nombres_archivos.insert(0, p_dest.name)
        else:
            carpeta_destino = str(p_dest)
    return {
        "destino": destino,
        "carpeta_destino": carpeta_destino,
        "carpeta_base": carpeta_destino,
        "carpeta_activa": carpeta_destino,
        "nombres_archivos": nombres_archivos,
        "archivos_guardados": [],
        "origen": origen,
        "rutas": rutas,
        "ruc": ruc,
        "quiere_500": quiere_500,
    }


def registrar_guardado_en_contexto(contexto, ruta):
    """Lleva un inventario compacto por subcarpeta para tareas largas (hasta 200+ archivos)."""
    if not isinstance(contexto, dict) or not ruta:
        return
    p = Path(ruta)
    lista = contexto.setdefault("archivos_guardados", [])
    entrada = {"carpeta": p.parent.name or str(p.parent), "archivo": p.name}
    if entrada not in lista:
        lista.append(entrada)


def resumen_guardados(contexto):
    """Devuelve {subcarpeta: {total, ultimos}} para que Colab no pierda la cuenta tras muchos pasos."""
    if not isinstance(contexto, dict):
        return {}
    lista = contexto.get("archivos_guardados") or []
    if not lista:
        return {}
    por_carpeta = {}
    for item in lista:
        c = item.get("carpeta") or "raiz"
        por_carpeta.setdefault(c, []).append(item.get("archivo", ""))
    return {
        carpeta: {"total": len(nombres), "ultimos": nombres[-5:]}
        for carpeta, nombres in por_carpeta.items()
    }


def resolver_ruta_guardado(contexto, sugerido="", indice=0, extension_defecto=".pdf", subcarpeta=""):
    """Resuelve la ruta absoluta de guardado respetando carpeta_activa, subcarpetas, {ruc} y colisiones."""
    ctx = contexto or {}
    ruc = str(ctx.get("ruc") or "").strip()
    carpeta_raw = str(ctx.get("carpeta_activa") or ctx.get("carpeta_destino") or "").strip()
    destino_raw = str(ctx.get("destino") or "").strip()

    # Si `sugerido` ya viene como ruta completa de Windows, se respeta su carpeta tras validar.
    sug_str = str(sugerido or "").strip()
    sug_norm = normalizar_ruta_windows(sug_str) if sug_str else ""
    if sug_norm:
        p_sug = validar_ruta_local(sug_norm, permitir_raiz=True)
        if p_sug.suffix:
            carpeta = p_sug.parent
            nombre_base = p_sug.name
        else:
            carpeta = p_sug
            nombre_base = ""
    else:
        if subcarpeta:
            carpeta = subcarpeta_en_contexto(ctx, subcarpeta=subcarpeta, crear=False, activar=False)
        elif carpeta_raw:
            carpeta = validar_ruta_local(carpeta_raw, permitir_raiz=True)
        elif destino_raw:
            p_d = validar_ruta_local(destino_raw, permitir_raiz=True)
            carpeta = p_d.parent if p_d.suffix else p_d
        else:
            carpeta = Path.home() / "Downloads"
        nombre_base = ""
        # Si `sugerido` incluye subcarpeta relativa (ej. "Administradores actuales\\cert.pdf").
        if sug_str and ("\\" in sug_str or "/" in sug_str):
            trozos = [t for t in re.split(r"[\\/]+", sug_str) if t.strip()]
            if len(trozos) >= 2:
                sub_rel = "\\".join(trozos[:-1])
                carpeta = subcarpeta_en_contexto(ctx, subcarpeta=sub_rel, crear=False, activar=False)
                nombre_base = trozos[-1]

    if not nombre_base:
        if sug_str and not sug_norm:
            nombre_base = sug_str
        else:
            nombres = list(ctx.get("nombres_archivos") or ())
            if nombres:
                idx = max(0, int(indice))
                if idx < len(nombres):
                    nombre_base = nombres[idx]
                else:
                    nombre_base = nombres[-1]
            elif destino_raw and Path(destino_raw).suffix:
                nombre_base = Path(destino_raw).name

    if not nombre_base:
        ext = extension_defecto if extension_defecto.startswith(".") else f".{extension_defecto}"
        if ruc:
            nombre_base = f"documento_{ruc}{ext}"
        else:
            marca = datetime.now().strftime("%Y%m%d_%H%M%S")
            nombre_base = f"documento_{marca}{ext}"

    if ruc:
        nombre_base = nombre_base.replace("{ruc}", ruc)
    else:
        nombre_base = nombre_base.replace("{ruc}", "sin_ruc")

    nombre_limpio = sanitizar_nombre_archivo(nombre_base, extension_defecto=extension_defecto)
    if not nombre_limpio:
        ext = extension_defecto if extension_defecto.startswith(".") else f".{extension_defecto}"
        nombre_limpio = f"documento_{datetime.now().strftime('%Y%m%d_%H%M%S')}{ext}"

    candidato = carpeta / nombre_limpio
    validar_ruta_local(str(candidato), permitir_raiz=False)
    if not candidato.exists():
        return candidato
    stem = candidato.stem
    suffix = candidato.suffix
    n = 2
    while True:
        alt = carpeta / f"{stem}_{n}{suffix}"
        if not alt.exists():
            return alt
        n += 1


def seleccionar_relevantes(meta, destino="", todos=None, maximo=4):
    activos = [s for s in (cargar_todos() if todos is None else todos) if s.activo]
    texto = r.clave(f"{meta} {destino}")
    tiene_ruc = bool(_extraer_ruc(meta))
    puntuados = []
    for sk in activos:
        score = 0
        for kw in sk.palabras_clave:
            k = r.clave(kw)
            if k and k in texto:
                score += 2
        if sk.slug == "guardar-archivo" and destino:
            score += 5
        if sk.slug == "navegacion-windows":
            score += 1
        if sk.slug == "autoaprendizaje":
            score += 1
        prioritario = tiene_ruc and sk.slug == SKILL_RUC_SLUG
        if score > 0 or prioritario:
            puntuados.append((1 if prioritario else 0, score, sk))
    puntuados.sort(key=lambda par: (-par[0], -par[1], par[2].slug))
    elegidos = [sk for _, _, sk in puntuados[:maximo]]
    return elegidos or activos[:2]


def resumen_skills_prompt(skills_activos):
    if not skills_activos:
        return "Sin skills activos."
    bloques = []
    for sk in skills_activos:
        extra = f" (rutina OpenCV: «{sk.rutina}»)" if sk.rutina else ""
        bloques.append(f"### Skill: {sk.nombre} [{sk.slug}]{extra}\n{sk.instrucciones}")
    return "\n\n".join(bloques)


def ejecutar_herramienta(nombre, parametros, contexto):
    """Herramientas locales deterministas que el agente puede invocar mediante `usar_skill`."""
    params = parametros if isinstance(parametros, dict) else {}
    clave_h = r.clave(nombre).replace(" ", "_")

    if clave_h in ("preparar_carpeta", "crear_carpeta"):
        sub = params.get("subcarpeta") or params.get("nombre") or ""
        objetivo = params.get("ruta") or params.get("destino") or ""
        if not sub and not objetivo:
            objetivo = contexto.get("carpeta_activa") or contexto.get("destino") or ""
        carpeta = subcarpeta_en_contexto(contexto, subcarpeta=sub, ruta=objetivo, crear=True, activar=True)
        return {
            "ok": True,
            "mensaje": f"Carpeta lista y activa para guardar: {carpeta}",
            "carpeta": str(carpeta),
        }

    if clave_h in ("verificar_archivo", "comprobar_archivo"):
        objetivo = str(params.get("ruta") or params.get("destino") or params.get("nombre") or "").strip()
        if not objetivo:
            objetivo = str(contexto.get("carpeta_activa") or contexto.get("destino") or "").strip()
        elif not normalizar_ruta_windows(objetivo):
            base_act = str(contexto.get("carpeta_activa") or contexto.get("carpeta_destino") or "")
            if base_act:
                objetivo = str(Path(base_act) / objetivo)
        p = validar_ruta_local(objetivo, permitir_raiz=True)
        if p.is_file():
            tam = p.stat().st_size
            return {
                "ok": True,
                "existe": True,
                "mensaje": f"Verificado: {p} ({recortes.formato_peso(tam)}).",
                "ruta": str(p),
                "bytes": tam,
            }
        if p.is_dir():
            recientes = sorted((f for f in p.iterdir() if f.is_file()),
                               key=lambda f: f.stat().st_mtime, reverse=True)[:10]
            nombres = [f"{f.name} ({recortes.formato_peso(f.stat().st_size)})" for f in recientes]
            return {
                "ok": True,
                "existe": bool(recientes),
                "mensaje": f"Carpeta {p}: " + (", ".join(nombres) if nombres else "sin archivos todavía."),
                "archivos": nombres,
            }
        return {"ok": False, "existe": False, "mensaje": f"Todavía no existe {p}."}

    if clave_h in ("mover_archivo", "copiar_archivo"):
        origen_s = params.get("origen") or contexto.get("origen") or ""
        destino_s = str(params.get("destino") or params.get("nombre") or "").strip()
        if not destino_s:
            destino_s = str(contexto.get("carpeta_activa") or contexto.get("destino") or "")
        elif not normalizar_ruta_windows(destino_s):
            base_act = str(contexto.get("carpeta_activa") or contexto.get("carpeta_destino") or "")
            if base_act:
                destino_s = str(Path(base_act) / destino_s)
        if not origen_s:
            descargas = Path.home() / "Downloads"
            if descargas.is_dir():
                patron_raw = str(params.get("extension") or "").strip()
                exts = {
                    (e.strip().lower() if e.strip().startswith(".") else "." + e.strip().lower())
                    for e in re.split(r"[,;\s]+", patron_raw) if e.strip()
                }
                archivos = [
                    f for f in descargas.iterdir()
                    if f.is_file() and (not exts or f.suffix.lower() in exts)
                ]
                if archivos:
                    origen_s = str(max(archivos, key=lambda f: f.stat().st_mtime))
        if not origen_s:
            raise ValueError("Indica el archivo de origen para mover o copiar.")
        p_orig = validar_ruta_local(origen_s, permitir_raiz=False)
        if not p_orig.is_file() or p_orig.is_symlink():
            raise ValueError(f"No se encontró el archivo de origen: {p_orig}")
        p_dest = validar_ruta_local(destino_s, permitir_raiz=True)
        if p_dest.is_dir() or not p_dest.suffix:
            p_dest.mkdir(parents=True, exist_ok=True)
            p_dest = p_dest / p_orig.name
        else:
            p_dest.parent.mkdir(parents=True, exist_ok=True)
        if clave_h == "copiar_archivo":
            shutil.copy2(p_orig, p_dest)
            verbo = "Copiado"
        else:
            shutil.move(str(p_orig), str(p_dest))
            verbo = "Movido"
        return {"ok": True, "mensaje": f"{verbo} en {p_dest} ({recortes.formato_peso(p_dest.stat().st_size)}).",
                "ruta": str(p_dest)}

    if clave_h in ("adaptar_imagen_500", "transformar_imagen_500", "recortar_500"):
        origen_s = params.get("origen") or contexto.get("origen") or ""
        destino_s = params.get("destino") or contexto.get("destino") or ""
        modo = params.get("modo") or recortes.CUADRADO
        if modo not in (recortes.CUADRADO, recortes.LIBRE, recortes.COMPLETA):
            modo = recortes.CUADRADO
        if not origen_s:
            raise ValueError("Indica la ruta local de la imagen a transformar.")
        p_orig = validar_ruta_local(origen_s, permitir_raiz=False)
        paso, _ = recortes.adaptar_imagen(p_orig, modo)
        if destino_s:
            p_dest = validar_ruta_local(destino_s, permitir_raiz=True)
            if p_dest.is_dir() or not p_dest.suffix:
                p_dest.mkdir(parents=True, exist_ok=True)
                p_dest = p_dest / f"{recortes.limpiar_nombre(p_orig.stem)}-500.png"
            guardado, peso = recortes.guardar_en(paso, p_dest)
        else:
            guardado, peso = recortes.exportar(paso, nombre=p_orig.stem + "-500")
        h, w = paso.imagen.shape[:2]
        return {
            "ok": True,
            "mensaje": f"Imagen adaptada ({w}×{h} px · {recortes.formato_peso(peso)}) guardada en {guardado}.",
            "ruta": str(guardado),
            "bytes": peso,
        }

    raise ValueError(f"Herramienta de skill desconocida: {nombre}")


@dataclass
class ProgresoAgente:
    nivel: int = 1
    sesiones_completadas: int = 0
    pasos_exitosos: int = 0
    limite_actual: int = ESCALONES[0]
    actualizado: str = ""

    def siguiente_escalon(self):
        for v in ESCALONES:
            if v > self.limite_actual:
                return v
        return ESCALONES[-1]

    def registrar_exito(self, pasos_realizados):
        self.sesiones_completadas += 1
        self.pasos_exitosos += max(1, int(pasos_realizados))
        indice = min(len(ESCALONES) - 1, self.sesiones_completadas // 2 + self.pasos_exitosos // 25)
        self.nivel = indice + 1
        self.limite_actual = max(self.limite_actual, ESCALONES[indice])
        self.actualizado = datetime.now().isoformat(timespec="seconds")
        guardar_progreso(self)
        return self

    def resumen(self):
        sig = self.siguiente_escalon()
        extra = f" → próximo {sig}" if sig > self.limite_actual else " (máximo)"
        return (f"Nivel {self.nivel}  ·  Límite automático: {self.limite_actual} pasos{extra}"
                f"  ·  {self.sesiones_completadas} tareas  ·  {self.pasos_exitosos} pasos")


def cargar_progreso(archivo=None):
    ruta = archivo or (r.DATOS / "agente_progreso.json")
    if not ruta.is_file():
        return ProgresoAgente()
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        limite = int(datos.get("limite_actual", ESCALONES[0]))
        limite = max(ESCALONES[0], min(ESCALONES[-1], limite))
        return ProgresoAgente(
            nivel=max(1, int(datos.get("nivel", 1))),
            sesiones_completadas=max(0, int(datos.get("sesiones_completadas", 0))),
            pasos_exitosos=max(0, int(datos.get("pasos_exitosos", 0))),
            limite_actual=limite,
            actualizado=str(datos.get("actualizado", "")),
        )
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return ProgresoAgente()


def guardar_progreso(progreso, archivo=None):
    ruta = archivo or (r.DATOS / "agente_progreso.json")
    r.directorio(ruta.parent)
    contenido = json.dumps({
        "nivel": progreso.nivel,
        "sesiones_completadas": progreso.sesiones_completadas,
        "pasos_exitosos": progreso.pasos_exitosos,
        "limite_actual": progreso.limite_actual,
        "actualizado": progreso.actualizado,
    }, ensure_ascii=False, indent=2) + "\n"
    r.escribir(ruta, contenido.encode("utf-8"))
