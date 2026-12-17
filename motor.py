"""Una sesión tiene exactamente una ventana destino y una fuente de decisiones."""
from collections import deque
from queue import Empty, Queue
import threading
import time

import vision
import asistente
from rutinas import Paso, Rutina
import windows as win


class Detenido(Exception):
    pass


class Sesion:
    def __init__(self, avisar):
        self.avisar = avisar
        self.teclas = win.Controles()
        self.puntero = None
        self.indice = None

    def revisar(self):
        if self.teclas.fin.is_set():
            raise Detenido
        if self.puntero is not None:
            if max(abs(a-b) for a, b in zip(win.cursor(), self.puntero)) > 10:
                raise Detenido

    def dormir(self, segundos):
        fin = time.monotonic() + segundos
        while time.monotonic() < fin:
            self.revisar()
            self.teclas.fin.wait(min(.03, max(0, fin-time.monotonic())))
        self.revisar()

    def vigilar(self, activar):
        self.puntero = win.cursor() if activar else None
        self.teclas.vigilando = activar

    def confirmar(self, titulo, mensaje, detalle=None):
        self.vigilar(False)
        self.teclas.aceptar.clear()
        self.avisar(titulo, mensaje, detalle)
        inicio = time.monotonic()
        while not self.teclas.aceptar.wait(.05):
            self.revisar()
            if time.monotonic() - inicio > 300:
                raise RuntimeError("Sesión cancelada por inactividad.")
        self.revisar()

    def iniciar(self, modo, practica=None, **opciones):
        with self.teclas:
            if practica:
                self.confirmar("Zona de práctica", "Con la práctica activa, pulsa F8 para empezar.")
            else:
                self.confirmar("Selecciona la ventana", "Activa la ventana de destino y pulsa F8 para vincularla.")
            self.ventana = win.Ventana(win.activa(), practica)
            if practica and self.ventana.hwnd != practica:
                raise RuntimeError("Para practicar activa solo la ventana de prueba.")
            self.dormir(.18)
            if modo == "grabar":
                return self.grabar()
            if modo == "ia":
                return self.guiar(**opciones)
            vision.iniciar_opencl()
            resultado = self.reproducir(**opciones)
            if practica:
                self.vigilar(False)
                self.dormir(.8)
            return resultado

    def grabar(self):
        rutina = Rutina.nueva()
        anteriores = deque(maxlen=4)
        ultimo = None
        self.avisar("Preparando la grabación", "Espera hasta que aparezca «Grabando».")
        while len(rutina.pasos) < 100:
            self.revisar()
            try:
                t, x, y, hwnd, sobre = self.teclas.clics.get_nowait()
            except Empty:
                if self.teclas.guardar.is_set():
                    break
                if win.activa() != self.ventana.hwnd:
                    self.teclas.grabando = False
                    if self.pausar_grabacion():
                        break
                    anteriores.clear()
                    ultimo = None
                    continue
                inicio = time.monotonic()
                try:
                    frame, rect = self.ventana.capturar()
                except RuntimeError:
                    if win.activa() != self.ventana.hwnd:
                        continue
                    raise
                anteriores.append((inicio, frame, rect))
                if not self.teclas.grabando:
                    self.teclas.grabando = True
                    self.avisar(f"Grabando · {len(rutina.pasos)} clics", "F9 guarda la rutina. Solo se guardan recortes, sin pulsaciones de teclado.")
                self.dormir(.048)
                continue
            if hwnd != self.ventana.hwnd or sobre != hwnd:
                continue
            previo = next((f for f in reversed(anteriores) if f[0] <= t), None)
            if not previo or t - previo[0] > .55:
                raise RuntimeError("Captura desactualizada. Repite la grabación más despacio.")
            _, frame, (ox, oy, ancho, alto) = previo
            if not (0 <= x-ox < ancho and 0 <= y-oy < alto):
                continue
            zona, punto = vision.recorte(frame, x-ox, y-oy)
            if vision.sin_detalle(zona):
                self.avisar("Clic omitido", "Zona sin detalle. Haz clic sobre texto o un icono. F9 guarda lo anterior.")
                continue
            espera = .6 if ultimo is None else round(min(5, max(.55, t-ultimo)), 2)
            ultimo = t
            rutina.pasos.append(Paso(f"Clic {len(rutina.pasos)+1}", zona, punto, espera=espera))
            self.avisar(f"Grabando · {len(rutina.pasos)} clics", "F9 guarda la rutina. F10 descarta la grabación.", (zona, punto))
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
                if win.activa() == self.ventana.hwnd:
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

    def ejecutar(self, frame, rect, punto, titulo, manual, ruc="", ia=False):
        destino = rect[0]+punto[0], rect[1]+punto[1]
        detalle = (*vision.recorte(frame, *punto, 200, 88), destino)
        if manual:
            mensaje = "F8 confirma el clic" + (f" y escribe {ruc}" if ruc else "")
            self.confirmar(titulo, mensaje + ". F10 cancela.", detalle)
            self.vigilar(True)
        self.avisar(titulo, "Verificando la posición antes del clic…", detalle)
        self.dormir(.2)
        actual, lugar = self.ventana.capturar()
        if lugar != rect or not vision.misma_zona(frame, actual, punto):
            raise RuntimeError("El control cambió antes del clic. Vuelve a buscarlo.")
        if ia and abs(frame[::6, ::6].astype(float) - actual[::6, ::6]).mean() > 4:
            raise RuntimeError("La pantalla cambió. Pide una nueva propuesta.")
        self.ventana.verificar(rect, punto)
        self.revisar()
        win.mover(destino)
        self.puntero = destino
        self.dormir(.09)
        self.ventana.verificar(rect, punto)
        self.revisar()
        if win.cursor() != destino:
            raise Detenido
        win.clic()
        if ruc:
            self.dormir(.18)
            self.ventana.verificar(rect, punto)
            self.revisar()
            win.escribir_ruc(ruc)

    def reproducir(self, rutina, automatico=False, ruc="", desde=0):
        total = len(rutina.pasos)
        for i in range(desde, total):
            self.indice = i
            self.revisar()
            paso = rutina.pasos[i]
            paso.validar()
            titulo = f"{i+1}/{total}  ·  {paso.nombre}"
            if paso.tipo == "pausa":
                self.confirmar(f"Tu turno  ·  {i+1}/{total}", paso.nombre)
                continue
            self.vigilar(True)
            self.avisar(titulo, "Mueve el ratón para detener la reproducción.")
            self.dormir(paso.espera)
            frame, rect, marca = self.buscar(paso, titulo)
            if paso.tipo == "radio" and vision.radio_marcado(frame, marca):
                self.avisar(titulo, "R.U.C. ya está seleccionado. Se omite el clic.")
                self.dormir(.5)
                continue
            dato = ruc if paso.tipo == "ruc" else ""
            if paso.tipo == "ruc" and not (len(dato) == 13 and dato.isascii() and dato.isdigit()):
                raise ValueError("Se requiere un RUC válido de 13 dígitos.")
            manual = not automatico or paso.tipo in ("ruc", "guardar")
            self.ejecutar(frame, rect, marca.punto, titulo, manual, dato)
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

    def guiar(self, meta, modelo, limite):
        previos = []
        for n in range(limite):
            titulo = f"Colab · {n+1}/{limite}"
            self.avisar(titulo, "Analizando la ventana seleccionada…")
            self.dormir(.65)
            frame, rect = self.ventana.capturar()
            propuesta = self.consultar(titulo, frame, meta, modelo, previos)
            if propuesta.accion != "clic":
                return ("Tu turno. " if propuesta.accion == "manual" else "Fin. ") + propuesta.motivo
            self.ejecutar(frame, rect, propuesta.punto, propuesta.motivo, True, ia=True)
            previos.append(propuesta.motivo)
        return f"Se alcanzó el límite elegido de {limite} clic(s)."
