"""Registro local de ejecuciones, capturas y muestras SFT para entrenamiento futuro."""
from datetime import datetime
import json
import os
from pathlib import Path
import secrets

import cv2 as cv

import rutinas as r

CARPETA_ENTRENAMIENTO = r.BASE / "entrenamiento"


def directorio_entrenamiento():
    """Garantiza la existencia de la carpeta local entrenamiento/."""
    carpeta = Path(CARPETA_ENTRENAMIENTO)
    if carpeta.is_symlink():
        raise ValueError("La carpeta de entrenamiento no puede ser un enlace simbólico.")
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def _append_linea(archivo, texto):
    directorio_entrenamiento()
    with archivo.open("a", encoding="utf-8") as fh:
        fh.write(texto + "\n")


class RegistroEntrenamiento:
    """Almacena una sesión agéntica con capturas, eventos, log y flujo aprendido."""

    def __init__(self, meta, modelo="", destino="", nombres_archivos="", activo=None):
        if activo is None:
            activo = os.getenv("VISION_BOT_ENTRENAMIENTO", "1").strip() != "0"
        self.activo = bool(activo)
        self.meta = (meta or "").strip()
        self.modelo = (modelo or "").strip()
        self.destino = (destino or "").strip()
        self.nombres_archivos = (nombres_archivos or "").strip()
        self.inicio = datetime.now()
        self.id_sesion = f"sesion_{self.inicio.strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(3)}"
        self.carpeta = None
        self.capturas = None
        self.pasos = []
        self.estado = "en_curso"
        self.resumen = ""
        self.raiz = directorio_entrenamiento()
        self.log_global = self.raiz / "ejecuciones.log"
        self.dataset_sft = self.raiz / "dataset_sft.jsonl"

        if not self.activo:
            return
        self.carpeta = self.raiz / self.id_sesion
        self.capturas = self.carpeta / "capturas"
        self.capturas.mkdir(parents=True, exist_ok=True)
        self._guardar_sesion()
        self._log(
            f"INICIO {self.id_sesion} | modelo={self.modelo or '-'} | "
            f"destino={self.destino or '-'} | meta={self.meta[:120]!r}"
        )

    def _log(self, mensaje):
        marca = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        _append_linea(self.log_global, f"[{marca}] {mensaje}")

    def _guardar_sesion(self):
        if not self.carpeta:
            return
        datos = {
            "id_sesion": self.id_sesion,
            "inicio": self.inicio.isoformat(timespec="seconds"),
            "meta": self.meta,
            "modelo": self.modelo,
            "destino": self.destino,
            "nombres_archivos": self.nombres_archivos,
            "estado": self.estado,
            "resumen": self.resumen,
            "total_pasos": len(self.pasos),
        }
        (self.carpeta / "sesion.json").write_text(
            json.dumps(datos, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def _guardar_jpg(self, ruta, frame, calidad=85):
        if frame is None:
            return False
        ok, buf = cv.imencode(".jpg", frame, [int(cv.IMWRITE_JPEG_QUALITY), calidad])
        if ok:
            ruta.write_bytes(buf.tobytes())
            return True
        return False

    def registrar_paso(self, paso_num, frame, frame_ia, detecciones_json,
                       accion_dict, resultado, latencia_ms=0):
        if not self.activo or not self.carpeta:
            return
        idx = int(paso_num)
        ruta_img = self.capturas / f"paso_{idx:03d}.jpg"
        tiene_img = self._guardar_jpg(ruta_img, frame, calidad=85)
        rel_img = f"capturas/{ruta_img.name}" if tiene_img else ""

        rel_radar = ""
        if frame_ia is not None and frame_ia is not frame:
            ruta_radar = self.capturas / f"paso_{idx:03d}_radar.jpg"
            if self._guardar_jpg(ruta_radar, frame_ia, calidad=82):
                rel_radar = f"capturas/{ruta_radar.name}"

        accion_limpia = dict(accion_dict or {})
        evento = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "sesion": self.id_sesion,
            "paso": idx,
            "latencia_ms": int(latencia_ms or 0),
            "imagen": rel_img,
            "imagen_radar": rel_radar,
            "detecciones_opencv": list(detecciones_json or []),
            "accion": accion_limpia,
            "resultado": str(resultado or "")[:400],
        }
        _append_linea(self.carpeta / "eventos.jsonl", json.dumps(evento, ensure_ascii=False))

        muestra_sft = {
            "sesion": self.id_sesion,
            "paso": idx,
            "imagen": str((self.carpeta / rel_img).relative_to(self.raiz)) if rel_img else "",
            "imagen_radar": str((self.carpeta / rel_radar).relative_to(self.raiz)) if rel_radar else "",
            "meta": self.meta,
            "destino": self.destino,
            "detecciones_opencv": list(detecciones_json or []),
            "respuesta_asistente": accion_limpia,
            "resultado": str(resultado or "")[:400],
            "latencia_ms": int(latencia_ms or 0),
        }
        _append_linea(self.dataset_sft, json.dumps(muestra_sft, ensure_ascii=False))

        self.pasos.append({
            "paso": idx,
            "accion": accion_limpia.get("accion", ""),
            "control_opencv": accion_limpia.get("control_opencv", ""),
            "motivo": accion_limpia.get("motivo", ""),
            "resultado": str(resultado or "")[:240],
            "latencia_ms": int(latencia_ms or 0),
            "imagen": rel_img,
        })
        self._log(
            f"{self.id_sesion} P{idx:03d} ({int(latencia_ms or 0)}ms) "
            f"{accion_limpia.get('accion', '?')} | {accion_limpia.get('motivo', '')} -> {str(resultado or '')[:140]}"
        )

    def finalizar(self, estado, resumen="", pasos_ok=0):
        if not self.activo or not self.carpeta:
            return
        self.estado = str(estado or "finalizado")
        self.resumen = str(resumen or "")[:500]
        self._guardar_sesion()
        flujo = {
            "id_sesion": self.id_sesion,
            "meta": self.meta,
            "modelo": self.modelo,
            "destino": self.destino,
            "nombres_archivos": self.nombres_archivos,
            "estado": self.estado,
            "pasos_ok": int(pasos_ok or 0),
            "resumen": self.resumen,
            "pasos": self.pasos,
        }
        (self.carpeta / "flujo_aprendido.json").write_text(
            json.dumps(flujo, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        self._log(
            f"FIN {self.id_sesion} | estado={self.estado} | pasos_ok={int(pasos_ok or 0)} | "
            f"resumen={self.resumen[:160]}"
        )


def resumen_entrenamiento():
    """Devuelve conteos rápidos de sesiones y muestras SFT en entrenamiento/."""
    raiz = directorio_entrenamiento()
    sesiones = [p for p in raiz.glob("sesion_*") if p.is_dir()]
    sft = raiz / "dataset_sft.jsonl"
    muestras = 0
    if sft.is_file():
        try:
            with sft.open("r", encoding="utf-8") as fh:
                muestras = sum(1 for linea in fh if linea.strip())
        except OSError:
            muestras = 0
    return {
        "carpeta": str(raiz),
        "sesiones": len(sesiones),
        "muestras_sft": muestras,
    }
