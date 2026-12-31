"""Una sesión tiene exactamente una ventana destino y una fuente de decisiones."""
from collections import deque
from pathlib import Path
from queue import Empty, Queue
from random import uniform
import threading
import time

import cv2 as cv

import agente
import autodidacta
import entrenamiento
import vision
import asistente
import portapapeles
from rutinas import (ENTRE_ACCIONES, ENTRE_TECLAS, MAX_PASOS, TECLAS, Paso, Rutina,
                     clave, nombre_disponible, nombres_guardados)
import skills as sk
import windows as win


class Detenido(Exception):
    pass


class Sesion:
    def __init__(self, avisar):
        self.avisar = avisar
        self.teclas = win.Controles()
        self.puntero = None
        self.indice = None
        self.aprendida = None

    def esperar_si_pausado(self, contexto_titulo="Sesión"):
        if self.teclas.fin.is_set():
            raise Detenido
        if not self.teclas.pausa.is_set():
            return False
        self.vigilar(False)
        self.avisar(f"En pausa · {contexto_titulo}", "Pulsa F8 o F10 para reanudar · F12 finaliza la sesión.")
        while self.teclas.pausa.is_set():
            if self.teclas.fin.is_set():
                raise Detenido
            self.teclas.fin.wait(.06)
        self.puntero = None
        if self.teclas.fin.is_set():
            raise Detenido
        self.avisar(f"Reanudando · {contexto_titulo}", "Continuando ejecución automática…")
        return True

    def revisar(self):
        if self.teclas.fin.is_set():
            raise Detenido
        if self.puntero is not None:
            umbral = 16 if self.teclas.modo_pausa else 10
            if max(abs(a-b) for a, b in zip(win.cursor(), self.puntero)) > umbral:
                if self.teclas.modo_pausa:
                    self.teclas.pausa.set()
                    self.puntero = None
                else:
                    raise Detenido

    def dormir(self, segundos):
        fin = time.monotonic() + segundos
        while time.monotonic() < fin:
            self.revisar()
            if self.teclas.pausa.is_set():
                self.esperar_si_pausado()
                return
            self.teclas.fin.wait(min(.03, max(0, fin-time.monotonic())))
        self.revisar()
        if self.teclas.pausa.is_set():
            self.esperar_si_pausado()

    def vigilar(self, activar):
        self.puntero = win.cursor() if activar else None
        self.teclas.vigilando = activar

    def confirmar(self, titulo, mensaje, detalle=None, corregible=False):
        self.vigilar(False)
        self.teclas.aceptar.clear()
        self.teclas.corregir.clear()
        self.avisar(titulo, mensaje, detalle)
        inicio = time.monotonic()
        while not self.teclas.aceptar.wait(.05):
            self.revisar()
            if corregible and self.teclas.corregir.is_set():
                return True
            if time.monotonic() - inicio > 300:
                raise RuntimeError("Sesión cancelada por inactividad.")
        self.revisar()
        return False

    def iniciar(self, modo, practica=None, escritorio=False, propia_hwnd=None, **opciones):
        if practica or modo == "ia":
            escritorio = False
        with self.teclas:
            if practica:
                self.confirmar("Zona de práctica", "Con la práctica activa, pulsa F8 para empezar.")
            elif modo == "capturar" and opciones.get("solo_destino"):
                self.confirmar("Capturar destino", "Apunta al lugar donde soltar el archivo o elemento y pulsa F8.")
            elif modo == "capturar":
                mensaje = ("Apunta al botón en cualquier ventana y pulsa F8 sin hacer clic."
                           if escritorio else "Activa la ventana, apunta al botón y pulsa F8 sin hacer clic.")
                self.confirmar("Capturar botón", mensaje)
            elif modo == "memoria":
                self.confirmar("Memoria local", "Reconozco el objetivo. Activa la ventana y pulsa F8. No se enviarán imágenes.")
            elif escritorio:
                aviso = ("Prepara tus ventanas y pulsa F8 para empezar a grabar en toda la pantalla."
                         if modo == "grabar" else
                         "Prepara las ventanas visibles y pulsa F8 para empezar en toda la pantalla.")
                self.confirmar("Toda la pantalla", aviso)
            else:
                self.confirmar("Selecciona la ventana", "Activa la ventana de destino y pulsa F8 para vincularla.")
            if escritorio:
                self.ventana = win.Pantalla(propia_hwnd=propia_hwnd)
            else:
                self.ventana = win.Ventana(win.activa(), practica, seguir_dialogos=(practica is None and modo != "ia"))
                if practica and self.ventana.hwnd != practica:
                    raise RuntimeError("Para practicar activa solo la ventana de prueba.")
            self.dormir(.18)
            if modo == "capturar":
                try:
                    frame, _, punto = self.leer_cursor()
                    en_pantalla = escritorio
                except RuntimeError:
                    if escritorio or opciones.get("solo_punto"):
                        raise
                    self.ventana = win.Pantalla(propia_hwnd=propia_hwnd)
                    frame, _, punto = self.leer_cursor()
                    en_pantalla = True
                if opciones.get("solo_destino"):
                    return Paso("Destino", tipo="arrastrar", destino=punto)
                if opciones.get("solo_punto"):
                    return Paso("Punto", tipo="punto", posicion=punto)
                paso = self.muestra(frame, punto, "Botón")
                if en_pantalla and not escritorio:
                    paso.posicion = None
                return paso
            if modo == "grabar":
                return self.grabar()
            if modo == "ia":
                return self.guiar(**opciones)
            if modo == "agente":
                return self.guiar_agente(**opciones)
            vision.iniciar_opencl()
            resultado = self.reproducir(**opciones)
            if practica:
                self.vigilar(False)
                self.dormir(.8)
            return resultado

    def _admite_ventana(self, hwnd):
        if isinstance(self.ventana, (win.Ventana, win.Pantalla)):
            return self.ventana.admite_hwnd(hwnd)
        return hwnd == self.ventana.hwnd

    def leer_cursor(self):
        frame, rect = self.ventana.capturar()
        x, y = win.cursor()
        punto = (x-rect[0], y-rect[1])
        self.ventana.verificar(rect, punto)
        self.revisar()
        return frame, rect, punto

    @staticmethod
    def muestra(frame, punto, nombre, espera=.75, tipo="clic"):
        zona, offset = vision.recorte(frame, *punto)
        if vision.sin_detalle(zona):
            raise ValueError("Zona sin detalle. Apunta al texto o al icono del botón.")
        return Paso(nombre, zona, offset, tipo, espera, punto)

    def grabar(self):
        rutina = Rutina.nueva()
        anteriores = deque(maxlen=10)
        ultimo = None
        ultimo_clic_izq = None  # (t, x, y) para fusionar doble clic automáticamente
        en_pantalla = isinstance(self.ventana, win.Pantalla)
        self.avisar("Preparando la grabación", "Espera hasta que aparezca «Grabando».")
        while len(rutina.pasos) < MAX_PASOS:
            self.revisar()
            try:
                evento = self.teclas.clics.get_nowait()
                t, x, y, hwnd, sobre = evento[:5]
                tipo_clic = evento[5] if len(evento) > 5 else "clic"
                origen_clic = evento[6] if len(evento) > 6 else "usuario"
            except Empty:
                if self.teclas.guardar.is_set():
                    break
                if not en_pantalla and not self._admite_ventana(win.activa()):
                    self.teclas.grabando = False
                    if self.pausar_grabacion():
                        break
                    anteriores.clear()
                    ultimo = None
                    ultimo_clic_izq = None
                    continue
                inicio = time.monotonic()
                try:
                    frame, rect = self.ventana.capturar()
                except RuntimeError:
                    if not en_pantalla and not self._admite_ventana(win.activa()):
                        continue
                    raise
                anteriores.append((inicio, frame, rect))
                if not self.teclas.grabando:
                    self.teclas.grabando = True
                    self.avisar(
                        f"Grabando · {len(rutina.pasos)} clics",
                        "Clic izq., doble clic y clic der. · F9 guarda la rutina (hasta 100 pasos).",
                    )
                self.dormir(.045)
                continue
            if en_pantalla:
                if sobre and not self.ventana.admite_hwnd(sobre):
                    continue
            elif not self._admite_ventana(hwnd) or not self._admite_ventana(sobre):
                continue

            # Fusión automática de doble clic izquierdo (dos clics en <= 0.36 s y <= 8 px).
            if (tipo_clic == "clic" and ultimo_clic_izq is not None and rutina.pasos
                    and rutina.pasos[-1].tipo == "clic"
                    and (t - ultimo_clic_izq[0]) <= 0.36
                    and max(abs(x - ultimo_clic_izq[1]), abs(y - ultimo_clic_izq[2])) <= 8):
                rutina.pasos[-1].tipo = "doble_clic"
                rutina.pasos[-1].nombre = f"Doble clic {len(rutina.pasos)}"
                ultimo_clic_izq = None
                ultimo = t
                self.avisar(
                    f"Grabando · {len(rutina.pasos)} clics",
                    "Doble clic detectado y fusionado · F9 guarda · F12 descarta.",
                    (rutina.pasos[-1].imagen, rutina.pasos[-1].punto),
                )
                continue

            previo = next((f for f in reversed(anteriores) if f[0] <= t), None)
            if previo is None and anteriores:
                previo = anteriores[0]
            if not previo:
                raise RuntimeError("Captura desactualizada. Repite la grabación más despacio.")
            if (t - previo[0]) > (3.5 if en_pantalla else 2.5):
                # Respaldo sin perder la grabación compleja: capturar al vuelo si el buffer quedó viejo.
                frame_now, rect_now = self.ventana.capturar()
                previo = (t, frame_now, rect_now)
            _, frame, (ox, oy, ancho, alto) = previo
            if not (0 <= x-ox < ancho and 0 <= y-oy < alto):
                continue
            zona, punto = vision.recorte(frame, x-ox, y-oy)
            if vision.sin_detalle(zona):
                self.avisar("Clic omitido", "Zona sin detalle. Haz clic sobre texto o un icono. F9 guarda lo anterior.")
                continue
            espera = .6 if ultimo is None else round(min(5, max(.45, t-ultimo)), 2)
            ultimo = t
            etiqueta_paso = "Clic derecho" if tipo_clic == "clic_derecho" else "Clic"
            if origen_clic == "agente":
                etiqueta_paso += " agente"
            rutina.pasos.append(Paso(
                f"{etiqueta_paso} {len(rutina.pasos)+1}", zona, punto,
                tipo=tipo_clic, espera=espera, posicion=(x-ox, y-oy),
            ))
            ultimo_clic_izq = (t, x, y) if tipo_clic == "clic" else None
            self.avisar(
                f"Grabando · {len(rutina.pasos)} clics",
                f"{etiqueta_paso} guardado · F9 guarda la rutina · F12 descarta.",
                (zona, punto),
            )
        self.teclas.grabando = False
        self.revisar()
        if not rutina.pasos:
            raise RuntimeError("No se grabaron clics.")
        rutina.guardar()
        return rutina

    def pausar_grabacion(self):
        self.teclas.aceptar.clear()
        self.avisar("Grabación en pausa", "Vuelve a la ventana original y pulsa F8. F9 guarda los clics ya grabados.")
        inicio = time.monotonic()
        while not self.teclas.guardar.wait(.05):
            self.revisar()
            if self.teclas.aceptar.is_set():
                self.teclas.aceptar.clear()
                if self._admite_ventana(win.activa()):
                    self.ventana.comprobar()
                    return False
            if time.monotonic() - inicio > 300:
                raise RuntimeError("Grabación cancelada por inactividad.")
        return True

    def buscar(self, paso, titulo):
        self.avisar(titulo, "Buscando el control con OpenCV…", (paso.imagen, paso.punto))
        limite = time.monotonic() + 12
        while True:
            frame, rect = self.ventana.capturar()
            marca = vision.localizar(frame, paso.imagen, paso.punto, cancelar=self.revisar)
            if marca:
                return frame, rect, marca
            if time.monotonic() >= limite:
                raise RuntimeError(f"No encontré «{paso.nombre}». Revisa el zoom o graba ese control.")
            self.dormir(.32)

    def esperar_entre_acciones(self, titulo):
        segundos = uniform(*ENTRE_ACCIONES)
        aviso = f"Espera de {segundos:.2f} s antes de la siguiente acción.".replace(".", ",", 1)
        self.avisar(titulo, aviso)
        self.dormir(segundos)

    def introducir(self, valor, escritura, rect, punto, titulo):
        if not valor.strip() or len(valor) > 200 or not valor.isprintable():
            raise ValueError("Solo se admite una línea visible de hasta 200 caracteres.")

        def comprobar():
            self.revisar()
            if punto is None:
                self.ventana.comprobar()
            else:
                self.ventana.verificar(rect, punto)
            self.revisar()

        comprobar()
        if escritura == "pegar":
            with portapapeles.temporal(valor) as listo:
                if listo:
                    comprobar()
                    win.control_v()
                    # Dejar que la aplicación lea el contenido antes de restaurarlo.
                    self.dormir(.30)
                    return
        for indice, caracter in enumerate(valor):
            self.avisar(titulo, f"Tecleando {indice+1} de {len(valor)} · F10 detiene la escritura.")
            if indice:
                self.dormir(uniform(*ENTRE_TECLAS))
            comprobar()
            win.enviar_unicode(caracter)

    def ingresar_con_sugerencia(self, frame, rect, punto, valor, titulo):
        """Ingresa un RUC de 13 dígitos y, si falta la lista amarilla, borra y retecleta el último dígito."""
        if not (valor.isascii() and valor.isdigit() and len(valor) == 13):
            raise ValueError("Se requiere un RUC de 13 dígitos.")
        destino = rect[0] + punto[0], rect[1] + punto[1]
        self.ventana.verificar(rect, punto)
        self.revisar()
        win.mover(destino)
        self.puntero = destino
        self.dormir(.05)
        win.clic()
        self.dormir(.08)
        win.enviar_tecla("ctrl+a")
        self.dormir(.05)
        win.enviar_tecla("retroceso")
        self.dormir(.06)

        pegado = False
        with portapapeles.temporal(valor) as listo:
            if listo:
                self.ventana.verificar(rect, punto)
                self.revisar()
                win.control_v()
                self.dormir(.16)
                pegado = True
        if not pegado:
            for ch in valor:
                self.revisar()
                win.teclear_caracter_real(ch)
                self.dormir(.03)

        def buscar_amarillo(timeout_s):
            limite_t = time.monotonic() + timeout_s
            while time.monotonic() < limite_t:
                self.revisar()
                f_now, _ = self.ventana.capturar()
                pt_sug = vision.detectar_sugerencia_amarilla(f_now, punto)
                if pt_sug is not None:
                    return pt_sug
                self.dormir(.05)
            return None

        self.avisar(titulo, f"Buscando sugerencia amarilla para RUC {valor}…")
        pt_sug = buscar_amarillo(0.45)
        intento = 0
        while pt_sug is None and intento < 2:
            intento += 1
            self.avisar(titulo, f"Sin lista amarilla · reintentando último dígito ({intento}/2)…")
            self.ventana.verificar(rect, punto)
            self.revisar()
            win.enviar_tecla("retroceso")
            self.dormir(.22)
            self.revisar()
            win.teclear_caracter_real(valor[-1])
            pt_sug = buscar_amarillo(1.6)

        if pt_sug is None:
            return f"RUC «{valor}» ingresado, pero no apareció la lista amarilla tras reintentar el último dígito."
        dest_sug = self.ventana.verificar(rect, pt_sug)
        self.revisar()
        win.mover(dest_sug)
        self.puntero = dest_sug
        self.dormir(.04)
        win.clic()
        return f"RUC «{valor}» ingresado y sugerencia amarilla seleccionada en {pt_sug}."

    def guardar_en_dialogo_windows(self, ruta_destino, titulo):
        """Escribe la ruta completa en el diálogo #32770 'Save As / Guardar como' y confirma."""
        ruta = sk.validar_ruta_local(str(ruta_destino), permitir_raiz=False)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        limite_dlg = time.monotonic() + 2.5
        dlg = None
        while time.monotonic() < limite_dlg:
            self.revisar()
            dlg = win.dialogo_guardar_activo()
            if dlg is not None:
                break
            self.dormir(.08)
        if dlg is None:
            raise RuntimeError("No detecté el diálogo «Save As / Guardar como» abierto.")
        hwnd_dlg, titulo_dlg = dlg
        self.avisar(titulo, f"Guardando en {ruta}…")
        campo = win.buscar_campo_nombre_dialogo(hwnd_dlg)
        if campo is not None:
            win.mover(campo)
            self.puntero = campo
            self.dormir(.05)
            win.clic()
            self.dormir(.10)
        else:
            win.enviar([
                win.Input(1, win.Entrada(tecla=win.Tecla(vk=0x12, flags=0))),
                win.Input(1, win.Entrada(tecla=win.Tecla(vk=0x4E, flags=0))),
                win.Input(1, win.Entrada(tecla=win.Tecla(vk=0x4E, flags=2))),
                win.Input(1, win.Entrada(tecla=win.Tecla(vk=0x12, flags=2))),
            ])
            self.dormir(.12)
        win.enviar_tecla("ctrl+a")
        self.dormir(.06)
        win.enviar_tecla("retroceso")
        self.dormir(.04)
        ruta_txt = str(ruta)
        pegado = False
        with portapapeles.temporal(ruta_txt) as listo:
            if listo:
                self.revisar()
                win.control_v()
                self.dormir(.15)
                pegado = True
        if not pegado:
            win.enviar_unicode(ruta_txt)
            self.dormir(.12)
        self.revisar()
        win.enviar_tecla("enter")

        limite_arch = time.monotonic() + 5.0
        while time.monotonic() < limite_arch:
            self.revisar()
            if ruta.is_file() and ruta.stat().st_size > 0:
                return True, f"Archivo guardado en {ruta} ({ruta.stat().st_size:,} bytes)."
            self.dormir(.12)
        dlg_sigue = win.dialogo_guardar_activo()
        if dlg_sigue is not None:
            return False, f"El diálogo «{titulo_dlg}» sigue abierto tras enviar {ruta.name}."
        return False, f"Se envió la ruta {ruta}, pero el archivo aún no aparece en disco."

    def capturar_pagina_completa(self, ruta_destino, titulo, caja_norm=None,
                                 scroll_completo=True, max_scrolls=5):
        """Captura únicamente el área de la página web (con scroll opcional) y la guarda en PNG."""
        ruta = sk.validar_ruta_local(str(ruta_destino), permitir_raiz=False)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        self.avisar(titulo, f"Capturando solo la página en {ruta.name}…")
        frame0, rect0 = self.ventana.capturar()
        rect_cli = win.rect_cliente_ventana()
        vista0 = vision.recortar_solo_pagina(frame0, rect0, rect_cli, caja_norm)
        vistas = [vista0]

        if scroll_completo and max_scrolls > 0:
            if rect_cli is not None:
                sx = rect_cli[0] + int(rect_cli[2] * 0.65)
                sy = rect_cli[1] + int(rect_cli[3] * 0.55)
            else:
                sx = rect0[0] + int(rect0[2] * 0.65)
                sy = rect0[1] + int(rect0[3] * 0.55)
            scrolls_hechos = 0
            try:
                win.mover((sx, sy))
                self.puntero = (sx, sy)
                self.dormir(.05)
                for _ in range(int(max_scrolls)):
                    self.revisar()
                    win.scroll(-6)
                    self.dormir(.28)
                    fi, ri = self.ventana.capturar()
                    vi = vision.recortar_solo_pagina(fi, ri, rect_cli, caja_norm)
                    prev = vistas[-1]
                    cx0 = int(vi.shape[1] * 0.28)
                    if (vi.shape == prev.shape
                            and float(cv.absdiff(vi[:, cx0:], prev[:, cx0:]).mean()) < 1.5):
                        break
                    vistas.append(vi)
                    scrolls_hechos += 1
            finally:
                if scrolls_hechos > 0:
                    for _ in range(scrolls_hechos + 1):
                        if self.teclas.fin.is_set():
                            break
                        try:
                            win.scroll(6)
                        except RuntimeError:
                            break
                        self.dormir(.12)
                    self.dormir(.15)

        final = vision.unir_capturas_vertical(vistas) if len(vistas) > 1 else vistas[0]
        ok, buf = cv.imencode(".png", final)
        if not ok:
            raise RuntimeError("No se pudo codificar la captura de pantalla en PNG.")
        ruta.write_bytes(buf.tobytes())
        h, w = final.shape[:2]
        return ruta, w, h, len(vistas), ruta.stat().st_size

    def ejecutar(self, frame, rect, punto, titulo, manual, ruc="", ia=False, corregible=False,
                 texto="", escritura="pegar", accion="clic", destino_arrastre=None, modo_agente=False):
        corregido = False
        while True:
            destino = rect[0]+punto[0], rect[1]+punto[1]
            detalle = (*vision.recorte(frame, *punto, 200, 88), destino)
            if not manual:
                break
            etiquetas = {
                "doble_clic": "F8 confirma el doble clic",
                "clic_derecho": "F8 confirma el clic derecho",
                "arrastrar": "F8 confirma arrastrar",
            }
            mensaje = etiquetas.get(accion, "F8 confirma el clic")
            if accion == "arrastrar" and destino_arrastre is not None:
                fx, fy = rect[0]+destino_arrastre[0], rect[1]+destino_arrastre[1]
                mensaje += f" hacia X {fx}, Y {fy}"
            if ruc or texto:
                valor = ruc or texto
                modo_esc = "pega con Ctrl+V" if escritura == "pegar" else "teclea"
                mensaje += f" y {modo_esc} «{valor[:50]}{'…' if len(valor)>50 else ''}»"
            if corregible:
                mensaje += ". F7 corrige con el cursor y aprende"
            if not self.confirmar(titulo, mensaje + ".", detalle, corregible):
                break
            frame, rect, punto = self.leer_cursor()
            self.muestra(frame, punto, "Corrección")
            corregido = True
        if manual:
            self.vigilar(True)
        mascara_antes = self.ventana.ultima_mascara if isinstance(self.ventana, win.Pantalla) else None
        self.avisar(titulo, "Verificando la posición antes del clic…", detalle)
        self.dormir(.05 if modo_agente else .2)
        actual, lugar = self.ventana.capturar()
        if lugar != rect:
            raise RuntimeError("El control cambió antes del clic. Vuelve a buscarlo.")
        if not vision.misma_zona(frame, actual, punto):
            cerca_panel = (mascara_antes is not None and
                           mascara_antes[0]-60 <= punto[0] <= mascara_antes[2]+60 and
                           mascara_antes[1]-60 <= punto[1] <= mascara_antes[3]+60)
            if cerca_panel:
                self.dormir(.1)
                actual2, lugar2 = self.ventana.capturar()
                if lugar2 != rect or not vision.misma_zona(actual, actual2, punto):
                    raise RuntimeError("El control cambió antes del clic. Vuelve a buscarlo.")
                actual = actual2
            else:
                raise RuntimeError("El control cambió antes del clic. Vuelve a buscarlo.")
        if ia and not modo_agente and abs(frame[::6, ::6].astype(float) - actual[::6, ::6]).mean() > 4:
            raise RuntimeError("La pantalla cambió. Pide una nueva propuesta.")
        self.ventana.verificar(rect, punto)
        fin_arrastre = None
        if accion == "arrastrar":
            if destino_arrastre is None:
                raise ValueError("El arrastre requiere un punto de destino.")
            fin_arrastre = self.ventana.verificar(rect, destino_arrastre)
        self.revisar()
        win.mover(destino)
        self.puntero = destino
        self.dormir(.04 if modo_agente else .09)
        self.ventana.verificar(rect, punto)
        self.revisar()
        if max(abs(a-b) for a, b in zip(win.cursor(), destino)) > 4:
            raise Detenido
        if accion == "doble_clic":
            win.doble_clic()
        elif accion == "clic_derecho":
            win.clic_derecho()
        elif accion == "arrastrar":
            win.arrastrar(destino, fin_arrastre,
                          al_mover=lambda p: setattr(self, "puntero", p), revisar=self.revisar)
        else:
            win.clic()
        if ruc or texto:
            self.dormir(.18)
            self.introducir(ruc or texto, escritura, rect, punto, titulo)
        return frame, punto, corregido

    def reproducir(self, rutina, automatico=False, ruc="", desde=0, aprender=False, hasta=None):
        total = len(rutina.pasos) if hasta is None else min(hasta, len(rutina.pasos))
        if not 0 <= desde < total:
            raise ValueError("Añade al menos un paso para iniciar la rutina.")
        rutina.validar()
        accion_previa = False
        for i in range(desde, total):
            self.indice = i
            self.revisar()
            paso = rutina.pasos[i]
            paso.validar()
            titulo = f"{i+1}/{total}  ·  {paso.nombre}"
            if paso.tipo == "pausa":
                self.confirmar(f"Tu turno  ·  {i+1}/{total}", paso.nombre)
                accion_previa = False
                continue
            self.vigilar(paso.tipo != "aprender")
            if paso.tipo == "espera":
                self.avisar(titulo, f"Esperando {paso.espera:g} s.")
                self.dormir(paso.espera)
                accion_previa = False
                continue
            if not paso.espera_aleatoria:
                self.avisar(titulo, f"Espera fija de {paso.espera:g} s.")
                self.dormir(paso.espera)
            elif accion_previa:
                self.esperar_entre_acciones(titulo)
            accion_previa = False
            if paso.tipo == "tecla":
                if not automatico:
                    self.confirmar(titulo, f"F8 confirma pulsar {TECLAS[paso.tecla]}.")
                    self.vigilar(True)
                self.ventana.comprobar()
                self.revisar()
                self.avisar(titulo, f"Enviando {TECLAS[paso.tecla]}…")
                win.enviar_tecla(paso.tecla)
                accion_previa = True
                continue
            if paso.tipo == "aprender":
                self.confirmar(titulo, "Enséñame el botón. Apunta sin pulsar y usa F8. Guardaré el recorte al confirmar.")
                frame, rect, punto = self.leer_cursor()
                self.muestra(frame, punto, paso.nombre)
            elif paso.tipo == "punto":
                frame, rect = self.ventana.capturar()
                punto = paso.posicion
            else:
                frame, rect, marca = self.buscar(paso, titulo)
                punto = marca.punto
                if paso.tipo == "radio" and vision.radio_marcado(frame, marca):
                    self.avisar(titulo, "R.U.C. ya está seleccionado. Se omite el clic.")
                    self.dormir(.5)
                    continue
            dato = ruc if paso.tipo == "ruc" else ""
            if paso.tipo == "ruc" and not (len(dato) == 13 and dato.isascii() and dato.isdigit()):
                raise ValueError("Se requiere un RUC válido de 13 dígitos.")
            manual = not automatico or paso.tipo in ("ruc", "texto", "guardar", "aprender", "punto")
            corregible = paso.tipo == "aprender" or (aprender and paso.tipo in ("clic", "doble_clic", "clic_derecho"))
            accion = paso.tipo if paso.tipo in ("doble_clic", "clic_derecho", "arrastrar") else "clic"
            visto, destino, corregido = self.ejecutar(
                frame, rect, punto, titulo, manual, dato, corregible=corregible,
                texto=paso.texto if paso.tipo == "texto" else "", escritura=paso.escritura,
                accion=accion, destino_arrastre=paso.destino)
            accion_previa = True
            if paso.tipo == "aprender" or corregido:
                borrador = rutina.copia() if rutina.archivo else rutina.copia(rutina.nombre[:60]+" · aprendida")
                tipo_nuevo = "clic" if paso.tipo == "aprender" else paso.tipo
                nuevo = self.muestra(visto, destino, paso.nombre, paso.espera, tipo=tipo_nuevo)
                nuevo.espera_aleatoria = paso.espera_aleatoria
                borrador.pasos[i] = nuevo
                borrador.guardar()
                self.aprendida = rutina = borrador
        self.revisar()
        return f"Rutina completada · {total-desde} pasos."

    def consultar(self, titulo, *args):
        # La espera de la red nunca bloquea F10. El hilo de red no controla el ratón.
        resultado = Queue()

        def solicitar():
            try:
                resultado.put(asistente.proponer(*args, self.revisar, self.teclas.fin))
            except Exception as exc:
                resultado.put(exc)

        threading.Thread(target=solicitar, daemon=True).start()
        inicio = time.monotonic()
        segundos = 0
        while True:
            self.revisar()
            if win.activa() != self.ventana.hwnd:
                self.teclas.fin.set()
                raise Detenido
            if time.monotonic() - inicio > segundos + 5:
                segundos = int(time.monotonic() - inicio)
                self.avisar(titulo, f"Esperando a Colab · {segundos} s. El modelo procesa una solicitud a la vez.")
            try:
                propuesta = resultado.get(timeout=.06)
            except Empty:
                continue
            self.revisar()
            if isinstance(propuesta, Exception):
                raise propuesta
            return propuesta

    def guiar(self, meta, modelo, limite, aprender=False):
        previos = []
        for n in range(limite):
            titulo = f"Colab · {n+1}/{limite}"
            if n:
                self.esperar_entre_acciones(titulo)
            self.avisar(titulo, "Analizando la ventana seleccionada…")
            if not n:
                self.dormir(.65)
            frame, rect = self.ventana.capturar()
            propuesta = self.consultar(titulo, frame, meta, modelo, previos)
            if propuesta.accion != "clic":
                return ("Tu turno. " if propuesta.accion == "manual" else "Fin. ") + propuesta.motivo
            visto, destino, corregido = self.ejecutar(
                frame, rect, propuesta.punto, propuesta.motivo, True, ia=True, corregible=aprender)
            if aprender:
                nombre = propuesta.motivo.strip() or f"Botón {n+1}"
                muestra = self.muestra(visto, destino, nombre)
                borrador = (self.aprendida.copia() if self.aprendida else
                            Rutina(nombre_disponible("IA · " + " ".join(meta.split())[:55], nombres_guardados()),
                                   objetivo=meta))
                borrador.pasos.append(muestra)
                borrador.guardar()
                self.aprendida = borrador
            previos.append(propuesta.motivo)
        return f"Se alcanzó el límite elegido de {limite} clic(s)."

    def consultar_agente(self, titulo, *args, **kwargs):
        resultado = Queue()

        def solicitar():
            try:
                resultado.put(agente.proponer_agente(*args, **kwargs, cancelar=self.revisar, detener=self.teclas.fin))
            except Exception as exc:
                resultado.put(exc)

        threading.Thread(target=solicitar, daemon=True).start()
        inicio = time.monotonic()
        segundos = 0
        en_pantalla = isinstance(self.ventana, win.Pantalla)
        while True:
            self.revisar()
            self.esperar_si_pausado(titulo)
            if not en_pantalla and not self._admite_ventana(win.activa()):
                self.teclas.fin.set()
                raise Detenido
            if time.monotonic() - inicio > segundos + 5:
                segundos = int(time.monotonic() - inicio)
                self.avisar(titulo, f"Agente pensando en Colab · {segundos} s · F10 pausa · F12 finaliza.")
            try:
                propuesta = resultado.get(timeout=.06)
            except Empty:
                continue
            self.revisar()
            if isinstance(propuesta, Exception):
                raise propuesta
            return propuesta

    def _registrar_paso_aprendido(self, meta, paso):
        borrador = (self.aprendida.copia() if self.aprendida else
                    Rutina(nombre_disponible("Agente · " + " ".join(meta.split())[:52], nombres_guardados()),
                           objetivo=meta))
        if len(borrador.pasos) < MAX_PASOS:
            borrador.pasos.append(paso)
            borrador.guardar()
            self.aprendida = borrador

    def _resolver_punto_agente(self, frame, accion, detecciones, mapa_det, usar_opencv):
        if accion.control_opencv and accion.control_opencv in mapa_det:
            det = mapa_det[accion.control_opencv]
            return det.punto, f"OpenCV {det.id_control} ({det.valor:.2f})"
        pt = accion.punto
        if not usar_opencv or pt == (0, 0):
            return pt, ""
        for d in detecciones:
            if d.valor >= 0.88 and max(abs(d.punto[0] - pt[0]), abs(d.punto[1] - pt[1])) <= 16:
                return d.punto, f"OpenCV snap {d.id_control} ({d.valor:.2f})"
        info = vision.analizar_punto_opencv(frame, pt)
        if info["ajustado"]:
            return info["punto"], f"Sobel ajustado {pt}->{info['punto']}"
        return pt, ""

    @staticmethod
    def _es_pestana_portal(titulo_ventana):
        t = clave(titulo_ventana or "")
        return any(k in t for k in ("portal de informacion", "consulta de companias", "supercias"))

    @staticmethod
    def _es_ventana_navegador(titulo_ventana):
        t = clave(titulo_ventana or "")
        return any(k in t for k in ("chrome", "edge", "brave", "opera", "firefox", "microsoft", ".pdf", "visor"))

    def volver_a_pestana_portal(self, catalogo, titulo, titulo_portal_visto=""):
        """Cierra de forma segura una pestaña extra de PDF/reporte y vuelve a PORTAL DE INFORMACIÓN."""
        tit_now = win.titulo_ventana(win.activa())
        if self._es_pestana_portal(tit_now):
            return True, "Ya estás en la pestaña principal del portal (PORTAL DE INFORMACIÓN)."

        cerrada = False
        if titulo_portal_visto or self._es_ventana_navegador(tit_now):
            self.avisar(titulo, f"Cerrando pestaña extra ({tit_now[:36]}) para volver al portal…")
            self.revisar()
            win.enviar_tecla("ctrl+w")
            cerrada = True
            self.dormir(.28)
            tit_despues = win.titulo_ventana(win.activa())
            if self._es_pestana_portal(tit_despues):
                return True, f"Pestaña extra cerrada ({tit_now[:36]}); regresaste al portal principal."

        # Respaldo visual: buscar la pestaña `pestana_portal_sc` en la barra superior y hacer clic.
        item_tab = next((it for it in (catalogo or ()) if "pestana_portal_sc" in clave(it["nombre"])), None)
        if item_tab is not None:
            f_now, r_now = self.ventana.capturar()
            entradas = [(item_tab["id"], item_tab["nombre"], "plantillas/", "plantilla", "",
                         item_tab["imagen"], item_tab["punto"])]
            dets = vision.escanear_candidatos(f_now, entradas, max_resultados=2, max_por_plantilla=1, cancelar=self.revisar)
            if dets:
                pt = dets[0].punto
                dest = self.ventana.verificar(r_now, pt)
                win.mover(dest)
                self.puntero = dest
                self.dormir(.05)
                win.clic()
                self.dormir(.25)
                tit_click = win.titulo_ventana(win.activa())
                return True, f"Clic en pestaña SC PORTAL ({tit_click[:45]})."

        tit_fin = win.titulo_ventana(win.activa())
        if cerrada:
            return False, f"Se cerró la pestaña extra, ventana actual: «{tit_fin[:55]}»."
        return False, f"No detecté pestaña extra cerrable (ventana actual: «{tit_fin[:55]}»)."

    def _auto_volver_si_pestana_extra(self, catalogo, titulo, titulo_portal_visto):
        """Tras guardar un PDF, cierra la pestaña secundaria (ej. Microso...) si no es el portal principal."""
        if not titulo_portal_visto:
            return ""
        self.dormir(.22)
        tit_post = win.titulo_ventana(win.activa())
        if not tit_post or self._es_pestana_portal(tit_post):
            return ""
        if self._es_ventana_navegador(tit_post):
            _, msg_v = self.volver_a_pestana_portal(catalogo, titulo, titulo_portal_visto)
            return " · " + msg_v
        return ""

    def guiar_agente(self, meta, modelo, limite=0, aprender=False, automatico=True,
                     auto_aumentar=True, destino="", rutinas_disponibles=(), skills_activos=None,
                     autodidacta_activo=True, nombres_archivos=""):
        cfg_agente = agente.cargar_config_agente()
        herr_cfg = cfg_agente.get("herramientas") or agente.HERRAMIENTAS_DEFECTO
        usar_radar = bool(autodidacta_activo and herr_cfg.get("radar_opencv", True))
        usar_flujos = bool(herr_cfg.get("nutrir_flujos_por_titulo", True))
        usar_mosaico = bool(autodidacta_activo and herr_cfg.get("enviar_mosaico_visual", True))
        usar_captura_pagina = bool(herr_cfg.get("captura_pagina", True))
        usar_archivos = bool(herr_cfg.get("carpetas_y_archivos", True))
        usar_retorno_tab = bool(herr_cfg.get("retorno_pestanas", True))
        usar_rutinas_locales = bool(herr_cfg.get("ejecutar_rutinas_locales", True))

        contexto = sk.analizar_solicitud(meta, destino, nombres_archivos)
        activos = sk.seleccionar_relevantes(meta, contexto["destino"], skills_activos)
        progreso = sk.cargar_progreso()
        limite_actual = int(limite) if limite and int(limite) > 0 else progreso.limite_actual
        techo = max(limite_actual, 2000 if auto_aumentar else sk.ESCALONES[-1])

        # Ordenar las rutinas por coincidencia de TÍTULO con la meta y riqueza de información.
        ranking_flujos = autodidacta.puntuar_flujos_para_meta(rutinas_disponibles, meta)
        rutinas_ordenadas = [info["rutina"] for info in ranking_flujos]
        nombres_rutinas = [r_.nombre for r_ in rutinas_ordenadas]
        mapa_rutinas = {clave(r_.nombre): r_ for r_ in rutinas_ordenadas}
        if usar_flujos and rutinas_ordenadas:
            contexto["indice_flujos_por_titulo"] = autodidacta.indice_flujos_por_titulo(rutinas_ordenadas, meta)
        etiquetas_skills = ", ".join(s.slug for s in activos[:3]) or "general"

        catalogo = autodidacta.construir_catalogo_visual(rutinas_ordenadas) if (usar_radar or usar_mosaico) else []
        inventario = (
            autodidacta.inventario_flujos(rutinas_ordenadas, catalogo, meta=meta)
            if (autodidacta_activo and usar_flujos) else None
        )
        enviar_mosaico = bool(usar_mosaico and catalogo)
        filtro_mosaico = ""

        registro = entrenamiento.RegistroEntrenamiento(
            meta, modelo=modelo, destino=contexto["destino"], nombres_archivos=nombres_archivos,
        )
        self.teclas.modo_pausa = bool(automatico)

        historial = []
        paso_num = 1
        pasos_ok = 0
        guardados_count = 0
        titulo_portal_visto = ""
        ultima_firma = None
        repeticiones = 0
        frame_anterior = None
        advertencia = ""
        verificado_destino = False
        estado_final = "limite"
        resumen_final = ""

        try:
            while True:
                self.revisar()
                self.esperar_si_pausado(f"Agente · {paso_num}/{limite_actual}")
                if paso_num > limite_actual:
                    if auto_aumentar and limite_actual < techo and repeticiones == 0:
                        limite_actual = min(techo, limite_actual + 25)
                        self.avisar(f"Progresión automática · {limite_actual} pasos",
                                    f"El agente sigue avanzando; límite ampliado automáticamente a {limite_actual} pasos.")
                        self.dormir(.2)
                    else:
                        break
                etiqueta_auto = "+auto" if auto_aumentar else ""
                titulo = f"Agente · {paso_num}/{limite_actual} {etiqueta_auto}".strip()
                if paso_num > 1:
                    self.vigilar(automatico)
                    self.dormir(0.24 if automatico else 0.22)
                else:
                    self.dormir(0.24)
                self.esperar_si_pausado(titulo)

                self.vigilar(False)
                self.avisar(titulo, "Capturando y escaneando controles con OpenCV…")
                frame, rect = self.ventana.capturar()
                titulo_activo = win.titulo_ventana(win.activa())
                contexto["titulo_ventana_activa"] = titulo_activo
                if self._es_pestana_portal(titulo_activo):
                    titulo_portal_visto = titulo_activo
                detecciones = (
                    autodidacta.escanear_pantalla_catalogo(frame, catalogo, cancelar=self.revisar)
                    if (usar_radar and catalogo) else []
                )
                det_json = autodidacta.detecciones_json(detecciones, frame.shape[1], frame.shape[0])
                mapa_det = {d.id_control: d for d in detecciones}
                frame_ia = autodidacta.anotar_captura(frame, detecciones) if detecciones else frame
                extras = []
                if enviar_mosaico:
                    mos = autodidacta.mosaico_flujos(catalogo, filtro_mosaico)
                    if mos is not None:
                        extras.append(mos)
                    enviar_mosaico = False
                    filtro_mosaico = ""

                dlg_info = win.dialogo_guardar_activo()
                estado_dialogo = (
                    {
                        "titulo": dlg_info[1],
                        "carpeta_activa": contexto.get("carpeta_activa") or contexto["carpeta_destino"],
                        "carpeta_destino": contexto["carpeta_destino"],
                        "nombres_archivos": list(contexto["nombres_archivos"]),
                    }
                    if dlg_info else None
                )

                if autodidacta_activo:
                    self.avisar(titulo, f"OpenCV: {len(detecciones)} control(es) · Consultando {modelo}…")
                else:
                    self.avisar(titulo, f"Analizando pantalla · Skills: {etiquetas_skills}…")

                inv_turno = inventario if (paso_num == 1 or extras) else None
                t0 = time.monotonic()
                extra_kw = {"estado_dialogo": estado_dialogo} if estado_dialogo is not None else {}
                accion = self.consultar_agente(
                    titulo, frame_ia, meta, modelo, historial, activos, contexto,
                    nombres_rutinas, paso_num, limite_actual, advertencia,
                    detecciones_opencv=det_json, inventario=inv_turno,
                    imagenes_extra=extras, **extra_kw,
                )
                latencia_ms = round((time.monotonic() - t0) * 1000)
                advertencia = ""
                accion_dict = {
                    "accion": accion.accion,
                    "control_opencv": accion.control_opencv,
                    "punto": list(accion.punto),
                    "punto2": list(accion.punto2),
                    "texto": accion.texto,
                    "tecla": accion.tecla,
                    "delta": accion.delta,
                    "skill": accion.skill,
                    "parametros": accion.parametros,
                    "motivo": accion.motivo,
                }

                # Detector de bucles: avisa y pausa si repite sin cambios en pantalla.
                firma = (accion.accion, accion.control_opencv, accion.punto[0] // 16, accion.punto[1] // 16,
                         accion.texto[:30], accion.tecla, accion.skill)
                cambio = (frame_anterior is None or frame_anterior.shape != frame.shape
                          or abs(frame_anterior[::8, ::8].astype(float) - frame[::8, ::8]).mean() >= 2.5)
                if firma == ultima_firma and not cambio:
                    repeticiones += 1
                else:
                    repeticiones = 0
                ultima_firma = firma
                frame_anterior = frame

                if repeticiones == 2:
                    advertencia = "La acción repetida no cambió la pantalla. Prueba otro control, scroll, tecla o usar_skill."
                elif repeticiones >= 3:
                    self.confirmar(f"Agente pausado · {paso_num}/{limite_actual}",
                                   "La pantalla no cambió tras varios intentos. Ajusta y pulsa F8 para continuar o F12 para finalizar.")
                    repeticiones = 0
                    historial.append(f"Paso {paso_num}: pausa asistida por usuario.")
                    continue

                if accion.accion == "fin":
                    nota_verif = ""
                    if contexto["destino"] and not verificado_destino:
                        try:
                            res_v = sk.ejecutar_herramienta("verificar_archivo", {"ruta": contexto["destino"]}, contexto)
                            nota_verif = "  " + res_v["mensaje"]
                        except ValueError:
                            pass
                    progreso.registrar_exito(max(1, pasos_ok))
                    resumen_final = (
                        f"Agente completó la tarea en {pasos_ok} paso(s). {accion.motivo}{nota_verif} "
                        f"[Nivel {progreso.nivel} · límite auto {progreso.limite_actual}]"
                    )
                    estado_final = "completado"
                    registro.registrar_paso(paso_num, frame, frame_ia, det_json, accion_dict, resumen_final, latencia_ms)
                    return resumen_final

                if accion.accion == "manual":
                    self.confirmar(f"Tu turno · {paso_num}/{limite_actual}",
                                   accion.motivo + "  Pulsa F8 para continuar (F12 finaliza).")
                    obs = f"Intervención manual completada ({accion.motivo})."
                    historial.append(f"Paso {paso_num}: {obs}")
                    registro.registrar_paso(paso_num, frame, frame_ia, det_json, accion_dict, obs, latencia_ms)
                    paso_num += 1
                    continue

                obs = ""
                if accion.accion == "esperar":
                    self.vigilar(automatico)
                    self.avisar(titulo, f"Esperando {accion.segundos:g} s · {accion.motivo}")
                    self.dormir(accion.segundos)
                    obs = f"Esperó {accion.segundos:g} s ({accion.motivo})."
                    historial.append(f"Paso {paso_num}: {obs}")
                    pasos_ok += 1
                elif accion.accion == "guardar_dialogo":
                    self.vigilar(False)
                    if not usar_archivos:
                        obs = "La herramienta de carpetas y guardado de archivos está desactivada en Prompt y Herramientas."
                        advertencia = obs
                    else:
                        try:
                            ruta_obj = sk.resolver_ruta_guardado(
                                contexto, sugerido=accion.texto, indice=guardados_count
                            )
                            ok_g, obs = self.guardar_en_dialogo_windows(ruta_obj, titulo)
                            if ok_g:
                                guardados_count += 1
                                verificado_destino = True
                                sk.registrar_guardado_en_contexto(contexto, ruta_obj)
                                if usar_retorno_tab:
                                    obs += self._auto_volver_si_pestana_extra(catalogo, titulo, titulo_portal_visto)
                            else:
                                advertencia = obs
                        except (ValueError, OSError, RuntimeError) as exc:
                            obs = f"Error al guardar en diálogo: {exc}"
                            advertencia = obs
                    self.avisar(titulo, obs[:95])
                    historial.append(f"Paso {paso_num}: guardar_dialogo -> {obs}")
                    pasos_ok += 1
                elif accion.accion == "usar_skill":
                    self.vigilar(False)
                    nombre_sk = clave(accion.skill).replace(" ", "_")
                    if nombre_sk in ("guardar_en_dialogo", "guardar_dialogo"):
                        if not usar_archivos:
                            obs = "La herramienta de carpetas y guardado está desactivada en Prompt y Herramientas."
                            advertencia = obs
                        else:
                            try:
                                sub_dlg = str(accion.parametros.get("subcarpeta") or "").strip()
                                if sub_dlg:
                                    sk.subcarpeta_en_contexto(contexto, subcarpeta=sub_dlg, crear=True, activar=True)
                                sug = str(accion.parametros.get("ruta") or accion.parametros.get("nombre") or accion.texto or "")
                                ruta_obj = sk.resolver_ruta_guardado(contexto, sugerido=sug, indice=guardados_count)
                                ok_g, obs = self.guardar_en_dialogo_windows(ruta_obj, titulo)
                                if ok_g:
                                    guardados_count += 1
                                    verificado_destino = True
                                    sk.registrar_guardado_en_contexto(contexto, ruta_obj)
                                    if usar_retorno_tab:
                                        obs += self._auto_volver_si_pestana_extra(catalogo, titulo, titulo_portal_visto)
                                else:
                                    advertencia = obs
                            except (ValueError, OSError, RuntimeError) as exc:
                                obs = f"Error en guardar_en_dialogo: {exc}"
                                advertencia = obs
                    elif nombre_sk in ("volver_pestana_portal", "regresar_portal", "cerrar_pestana_pdf", "volver_portal"):
                        if not usar_retorno_tab:
                            obs = "El retorno automático de pestañas está desactivado en Prompt y Herramientas."
                        else:
                            try:
                                _, obs = self.volver_a_pestana_portal(catalogo, titulo, titulo_portal_visto)
                            except RuntimeError as exc:
                                obs = f"Error al volver al portal: {exc}"
                                advertencia = obs
                    elif nombre_sk in ("guardar_captura", "capturar_pagina", "captura_pagina", "screenshot"):
                        if not usar_captura_pagina:
                            obs = "La captura de página web está desactivada en Prompt y Herramientas."
                            advertencia = obs
                        else:
                            try:
                                sub_cap = str(accion.parametros.get("subcarpeta") or "").strip()
                                if sub_cap:
                                    sk.subcarpeta_en_contexto(contexto, subcarpeta=sub_cap, crear=True, activar=True)
                                sug_cap = str(
                                    accion.parametros.get("ruta")
                                    or accion.parametros.get("nombre")
                                    or f"CAPTURA_{contexto.get('ruc') or 'pagina'}.png"
                                )
                                sc_raw = accion.parametros.get("scroll_completo", True)
                                sc_bool = (
                                    sc_raw.strip().lower() not in ("false", "0", "no")
                                    if isinstance(sc_raw, str) else bool(sc_raw)
                                )
                                caja_cap = accion.parametros.get("caja")
                                ruta_cap = sk.resolver_ruta_guardado(
                                    contexto, sugerido=sug_cap, extension_defecto=".png",
                                )
                                p_cap, cw, ch, tramos, tam_cap = self.capturar_pagina_completa(
                                    ruta_cap, titulo, caja_norm=caja_cap, scroll_completo=sc_bool,
                                )
                                verificado_destino = True
                                sk.registrar_guardado_en_contexto(contexto, p_cap)
                                obs = (
                                    f"Captura de página guardada en {p_cap} "
                                    f"({cw}×{ch} px, {tramos} tramo(s), {tam_cap:,} bytes)."
                                )
                            except (ValueError, OSError, RuntimeError) as exc:
                                obs = f"Error al guardar captura de página: {exc}"
                                advertencia = obs
                    elif nombre_sk in ("autocompletar", "ingresar_ruc"):
                        valor_ruc = str(accion.parametros.get("ruc") or accion.parametros.get("valor") or contexto.get("ruc") or accion.texto)
                        pt_obj, _ = self._resolver_punto_agente(frame, accion, detecciones, mapa_det, autodidacta_activo)
                        if pt_obj == (0, 0):
                            obs = "Indica el punto o control_opencv del campo RUC."
                        else:
                            try:
                                obs = self.ingresar_con_sugerencia(frame, rect, pt_obj, valor_ruc, titulo)
                            except (ValueError, RuntimeError) as exc:
                                obs = f"Error al autocompletar RUC: {exc}"
                                advertencia = obs
                    elif nombre_sk in ("ver_flujos", "inspeccionar_flujos"):
                        filtro_mosaico = str(accion.parametros.get("rutina") or "")
                        enviar_mosaico = bool(catalogo)
                        obs = (f"Mosaico visual ({len(catalogo)} controles) preparado para el siguiente turno."
                               if catalogo else "No hay plantillas visuales cargadas aún.")
                    elif nombre_sk == "probar_plantilla_opencv":
                        pid = str(accion.parametros.get("id") or "").strip().upper()
                        pnom = clave(str(accion.parametros.get("nombre") or ""))
                        item = next(
                            (it for it in catalogo if (pid and it["id"] == pid) or (pnom and pnom in clave(it["nombre"]))),
                            None,
                        )
                        if item is None:
                            obs = f"No se encontró la plantilla {pid or pnom} en el catálogo."
                        else:
                            try:
                                marca = vision.localizar(frame, item["imagen"], item["punto"], cancelar=self.revisar)
                            except vision.Ambiguo:
                                entradas_una = [(
                                    item["id"], item["nombre"], "plantillas/", item["tipo_paso"],
                                    "", item["imagen"], item["punto"],
                                )]
                                multi = vision.escanear_candidatos(
                                    frame, entradas_una, max_resultados=10,
                                    max_por_plantilla=10, cancelar=self.revisar,
                                )
                                multi.sort(key=lambda d: (d.punto[1], d.punto[0]))
                                if not multi:
                                    obs = f"OpenCV: {item['id']} ({item['nombre']}) no se pudo enumerar en pantalla."
                                else:
                                    ax = max(1, frame.shape[1] - 1)
                                    ay = max(1, frame.shape[0] - 1)
                                    coords = [
                                        f"({round(d.punto[0] * 1000 / ax)}, {round(d.punto[1] * 1000 / ay)}) [{d.valor:.2f}]"
                                        for d in multi
                                    ]
                                    obs = f"OpenCV halló {len(multi)} instancia(s) de {item['id']} ({item['nombre']}) de arriba abajo: " + ", ".join(coords)
                            else:
                                if marca is None:
                                    obs = f"OpenCV: {item['id']} ({item['nombre']}) no es visible en la pantalla actual."
                                else:
                                    nx = round(marca.punto[0] * 1000 / max(1, frame.shape[1] - 1))
                                    ny = round(marca.punto[1] * 1000 / max(1, frame.shape[0] - 1))
                                    obs = f"OpenCV halló {item['id']} ({item['nombre']}) en ({nx}, {ny}) con score {marca.valor:.3f}."
                    elif nombre_sk == "guardar_skill_aprendido":
                        nom_sk = str(accion.parametros.get("nombre") or "").strip()
                        instr_sk = str(accion.parametros.get("instrucciones") or "").strip()
                        desc_sk = str(accion.parametros.get("descripcion") or "Skill aprendido por el agente.").strip()
                        kws_raw = accion.parametros.get("palabras_clave") or ""
                        kws = [c.strip() for c in str(kws_raw).split(",") if c.strip()]
                        rut_sk = str(accion.parametros.get("rutina") or "").strip()
                        try:
                            guardado = sk.guardar_skill(sk.Skill(
                                slug=sk.slug_seguro(nom_sk),
                                nombre=nom_sk,
                                descripcion=desc_sk,
                                palabras_clave=kws,
                                instrucciones=instr_sk,
                                activo=True,
                                rutina=rut_sk,
                            ))
                            obs = f"Skill guardado en skills/{guardado.slug}.md."
                        except (ValueError, OSError) as exc:
                            obs = f"No se pudo guardar el skill: {exc}"
                    elif nombre_sk == "ejecutar_rutina":
                        if not usar_rutinas_locales:
                            obs = "La ejecución de rutinas grabadas está desactivada en Prompt y Herramientas."
                        else:
                            objetivo_r = str(accion.parametros.get("nombre") or accion.parametros.get("rutina")
                                             or accion.parametros.get("valor") or "")
                            rutina_obj = mapa_rutinas.get(clave(objetivo_r))
                            if rutina_obj is None:
                                for s in activos:
                                    if s.rutina and clave(s.rutina) in mapa_rutinas:
                                        rutina_obj = mapa_rutinas[clave(s.rutina)]
                                        break
                            if rutina_obj is None:
                                obs = f"No se encontró la rutina «{objetivo_r}»."
                            else:
                                self.avisar(titulo, f"Skill rutina · ejecutando «{rutina_obj.nombre}»…")
                                obs = self.reproducir(rutina_obj, automatico=automatico, ruc=contexto["ruc"], aprender=False)
                    else:
                        try:
                            res_sk = sk.ejecutar_herramienta(accion.skill, accion.parametros, contexto)
                            obs = res_sk["mensaje"]
                            if nombre_sk in ("verificar_archivo", "comprobar_archivo") and res_sk.get("existe"):
                                verificado_destino = True
                            if nombre_sk in ("mover_archivo", "copiar_archivo") and res_sk.get("ruta"):
                                sk.registrar_guardado_en_contexto(contexto, res_sk["ruta"])
                                verificado_destino = True
                        except (ValueError, OSError) as exc:
                            obs = f"Error en skill {accion.skill}: {exc}"
                    self.avisar(titulo, f"Skill {accion.skill} · {obs[:90]}")
                    historial.append(f"Paso {paso_num}: usar_skill({accion.skill}) -> {obs}")
                    pasos_ok += 1
                elif accion.accion == "tecla":
                    if not automatico:
                        self.confirmar(titulo, f"F8 confirma pulsar {TECLAS[accion.tecla]} · {accion.motivo}.")
                    self.vigilar(True)
                    self.ventana.comprobar()
                    self.revisar()
                    self.avisar(titulo, f"Tecla {TECLAS[accion.tecla]} · {accion.motivo}")
                    win.enviar_tecla(accion.tecla)
                    if aprender:
                        self._registrar_paso_aprendido(meta, Paso(accion.motivo, tipo="tecla", tecla=accion.tecla))
                    obs = f"Tecla {accion.tecla} ({accion.motivo})."
                    historial.append(f"Paso {paso_num}: {obs}")
                    pasos_ok += 1
                elif accion.accion == "scroll":
                    if not automatico:
                        self.confirmar(titulo, f"F8 confirma desplazar ({accion.delta}) · {accion.motivo}.")
                    self.vigilar(True)
                    if accion.punto != (0, 0):
                        dest = self.ventana.verificar(rect, accion.punto)
                        win.mover(dest)
                        self.puntero = dest
                        self.dormir(.05)
                    self.revisar()
                    self.avisar(titulo, f"Desplazando · {accion.motivo}")
                    win.scroll(accion.delta)
                    obs = f"Scroll {accion.delta} ({accion.motivo})."
                    historial.append(f"Paso {paso_num}: {obs}")
                    pasos_ok += 1
                elif accion.accion == "escribir":
                    pt_obj, nota_cv = self._resolver_punto_agente(frame, accion, detecciones, mapa_det, autodidacta_activo)
                    es_ruc = len(accion.texto) == 13 and accion.texto.isascii() and accion.texto.isdigit()
                    try:
                        if pt_obj != (0, 0) and es_ruc:
                            obs = self.ingresar_con_sugerencia(frame, rect, pt_obj, accion.texto, titulo)
                            pasos_ok += 1
                        elif pt_obj != (0, 0):
                            visto, pt_dest, _ = self.ejecutar(
                                frame, rect, pt_obj, accion.motivo, not automatico,
                                ia=True, texto=accion.texto, escritura="pegar", modo_agente=True,
                            )
                            if aprender:
                                try:
                                    muestra = self.muestra(visto, pt_dest, accion.motivo, tipo="texto")
                                    muestra.texto = accion.texto
                                    self._registrar_paso_aprendido(meta, muestra)
                                    if autodidacta_activo:
                                        catalogo = autodidacta.construir_catalogo_visual([*rutinas_disponibles, self.aprendida])
                                except ValueError:
                                    pass
                            sufijo = f" [{nota_cv}]" if nota_cv else ""
                            obs = f"Escribió «{accion.texto[:40]}»{sufijo} ({accion.motivo})."
                            pasos_ok += 1
                        else:
                            if not automatico:
                                self.confirmar(titulo, f"F8 confirma escribir «{accion.texto[:45]}» · {accion.motivo}.")
                            self.vigilar(True)
                            self.ventana.comprobar()
                            self.revisar()
                            self.introducir(accion.texto, "pegar", rect, None, titulo)
                            obs = f"Escribió «{accion.texto[:40]}» ({accion.motivo})."
                            pasos_ok += 1
                        if accion.tecla == "enter":
                            self.dormir(.15)
                            self.revisar()
                            win.enviar_tecla("enter")
                    except RuntimeError as exc:
                        if "cambi" in str(exc).lower():
                            obs = f"Pantalla cambió antes de escribir; reevaluando ({exc})."
                            advertencia = "La zona del campo cambió justo antes de escribir. Revisa la captura actual y reintenta."
                        else:
                            raise
                    historial.append(f"Paso {paso_num}: {obs}")
                else:
                    pt_obj, nota_cv = self._resolver_punto_agente(frame, accion, detecciones, mapa_det, autodidacta_activo)
                    try:
                        visto, pt_dest, _ = self.ejecutar(
                            frame, rect, pt_obj, accion.motivo, not automatico,
                            ia=True, corregible=aprender and accion.accion != "arrastrar",
                            accion=accion.accion,
                            destino_arrastre=accion.punto2 if accion.accion == "arrastrar" else None,
                            modo_agente=True,
                        )
                        if aprender:
                            try:
                                muestra = self.muestra(visto, pt_dest, accion.motivo, tipo=accion.accion)
                                if accion.accion == "arrastrar":
                                    muestra.destino = accion.punto2
                                self._registrar_paso_aprendido(meta, muestra)
                                if autodidacta_activo:
                                    catalogo = autodidacta.construir_catalogo_visual([*rutinas_disponibles, self.aprendida])
                            except ValueError:
                                pass
                        sufijo = f" [{nota_cv}]" if nota_cv else ""
                        obs = f"{accion.accion} en {pt_obj}{sufijo} ({accion.motivo})."
                        pasos_ok += 1
                    except RuntimeError as exc:
                        if "cambi" in str(exc).lower():
                            obs = f"Pantalla cambió antes de {accion.accion}; reevaluando ({exc})."
                            advertencia = f"La zona objetivo cambió justo antes de {accion.accion}. Revisa la nueva captura y elige el control."
                        else:
                            raise
                    historial.append(f"Paso {paso_num}: {obs}")

                registro.registrar_paso(paso_num, frame, frame_ia, det_json, accion_dict, obs, latencia_ms)
                paso_num += 1

            if pasos_ok >= 10:
                progreso.registrar_exito(pasos_ok)
            resumen_final = f"El agente completó {pasos_ok} pasos (límite {limite_actual}). Puedes continuar si falta algo."
            return resumen_final
        except Detenido:
            estado_final = "detenido"
            resumen_final = f"Sesión finalizada por el usuario tras {pasos_ok} paso(s)."
            raise
        except Exception as exc:
            estado_final = "error"
            resumen_final = str(exc)
            raise
        finally:
            self.teclas.modo_pausa = False
            registro.finalizar(estado_final, resumen_final, pasos_ok)
