"""Una sesión tiene exactamente una ventana destino y una fuente de decisiones."""
from collections import deque
from queue import Empty, Queue
from random import uniform
import threading
import time

import vision
import asistente
import portapapeles
from rutinas import ENTRE_ACCIONES, ENTRE_TECLAS, Paso, Rutina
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

    def iniciar(self, modo, practica=None, **opciones):
        with self.teclas:
            if practica:
                self.confirmar("Zona de práctica", "Con la práctica activa, pulsa F8 para empezar.")
            elif modo == "capturar":
                self.confirmar("Capturar botón", "Activa la ventana, apunta al botón y pulsa F8 sin hacer clic.")
            elif modo == "memoria":
                self.confirmar("Memoria local", "Reconozco el objetivo. Activa la ventana y pulsa F8. No se enviarán imágenes.")
            else:
                self.confirmar("Selecciona la ventana", "Activa la ventana de destino y pulsa F8 para vincularla.")
            self.ventana = win.Ventana(win.activa(), practica)
            if practica and self.ventana.hwnd != practica:
                raise RuntimeError("Para practicar activa solo la ventana de prueba.")
            self.dormir(.18)
            if modo == "capturar":
                frame, _, punto = self.leer_cursor()
                if opciones.get("solo_punto"):
                    return Paso("Punto", tipo="punto", posicion=punto)
                return self.muestra(frame, punto, "Botón")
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
            rutina.pasos.append(Paso(f"Clic {len(rutina.pasos)+1}", zona, punto, espera=espera,
                                     posicion=(x-ox, y-oy)))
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

    def ejecutar(self, frame, rect, punto, titulo, manual, ruc="", ia=False, corregible=False,
                 texto="", escritura="pegar"):
        corregido = False
        while True:
            destino = rect[0]+punto[0], rect[1]+punto[1]
            detalle = (*vision.recorte(frame, *punto, 200, 88), destino)
            if not manual:
                break
            mensaje = "F8 confirma el clic"
            if ruc or texto:
                valor = ruc or texto
                accion = "pega con Ctrl+V" if escritura == "pegar" else "teclea"
                mensaje += f" y {accion} «{valor[:50]}{'…' if len(valor)>50 else ''}»"
            if corregible:
                mensaje += ". F7 corrige con el cursor y aprende"
            if not self.confirmar(titulo, mensaje + ".", detalle, corregible):
                break
            frame, rect, punto = self.leer_cursor()
            self.muestra(frame, punto, "Corrección")
            corregido = True
        if manual:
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
            corregible = paso.tipo == "aprender" or (aprender and paso.tipo == "clic")
            visto, destino, corregido = self.ejecutar(
                frame, rect, punto, titulo, manual, dato, corregible=corregible,
                texto=paso.texto if paso.tipo == "texto" else "", escritura=paso.escritura)
            accion_previa = True
            if paso.tipo == "aprender" or corregido:
                borrador = rutina.copia() if rutina.archivo else rutina.copia(rutina.nombre[:60]+" · aprendida")
                nuevo = self.muestra(visto, destino, paso.nombre, paso.espera)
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
                            Rutina("IA · " + " ".join(meta.split())[:55], objetivo=meta))
                borrador.pasos.append(muestra)
                borrador.guardar()
                self.aprendida = borrador
            previos.append(propuesta.motivo)
        return f"Se alcanzó el límite elegido de {limite} clic(s)."
