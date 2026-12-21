"""Editores visuales de pasos, secuencias, JSON y transformador de imágenes 500×500 ≤ 1 MB."""
from dataclasses import replace
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

import cv2 as cv

import recortes
import skills as sk
import vision
from rutinas import (TIPOS, VISUALES, ESCRITURAS, TECLAS, RECURSOS, MAX_BYTES, MAX_LADO,
                     Paso, Rutina, leer_png, catalogo, clave, secuencia, desde_texto)
from estilo import (FONDO, PANEL, ALTO, LINEA, LETRA, SUAVE, MENTA, TINTA, ORO, SELEC,
                    px, fuente, bloque, etiqueta, boton, campo, check, objetivo, punto_canvas,
                    foto, foto_pil, menu_contextual, abrir_menu)


class VistaEditor:
    def __init__(self, panel, titulo, ancho, alto, accion):
        self.panel = panel
        self.win = panel.tarjeta(ancho, alto, self.aplicar, controlador=self)
        self.area = bloque(self.win)
        self.area.pack(fill="both", expand=True, padx=px(24), pady=px(20))
        encabezado = bloque(self.area)
        encabezado.pack(fill="x", pady=(0, px(14)))
        etiqueta(encabezado, titulo, 21, LETRA, True).pack(side="left")
        self.etapa = etiqueta(encabezado, "", 13, MENTA, True)
        self.etapa.pack(side="right")
        self.pie = bloque(self.area)
        self.pie.pack(side="bottom", fill="x", pady=(px(10), 0))
        boton(self.pie, accion, self.aplicar, True).pack(side="right")
        boton(self.pie, "Cancelar", self.cancelar).pack(side="right", padx=px(10))

    def cancelar(self):
        self.panel.volver()

    def aplicar(self):
        try:
            rutina, idx = self.resultado()
            self.panel.persistir(rutina, idx)
        except (ValueError, OSError, TypeError, cv.error, RecursionError) as exc:
            return self.panel.informar("Revisa los datos", str(exc)[:350])
        self.panel.volver()

    def texto(self, parent, **kwargs):
        return tk.Text(parent, bg=FONDO, fg=LETRA, insertbackground=MENTA, selectbackground=ALTO,
                       relief="flat", undo=True, padx=px(10), pady=px(8), **kwargs)


class CrearRutina(VistaEditor):
    def __init__(self, panel, anexar=False):
        self.anexar = anexar
        super().__init__(panel, "Añadir botones" if anexar else "Nueva rutina", 748, 524,
                         "Añadir pasos" if anexar else "Crear rutina")
        self.opciones = catalogo(panel.rutinas)
        self.nombre = tk.StringVar()
        self.etapa.config(text="POR NOMBRES")
        if not anexar:
            etiqueta(self.area, "Nombre de la rutina", 14, LETRA, True).pack(anchor="w")
            entrada = campo(self.area, self.nombre)
            entrada.pack(fill="x", pady=(px(4), px(12)))
            entrada.focus_set()
        etiqueta(self.area, "Escribe un botón por línea, sepáralos con comas o arrastra imágenes a la ventana.",
                 14, SUAVE).pack(anchor="w")
        self.resumen = etiqueta(self.area, "", 13, MENTA, anchor="w")
        self.resumen.pack(side="bottom", fill="x", pady=(px(10), 0))
        cuerpo = bloque(self.area)
        cuerpo.pack(fill="both", expand=True, pady=(px(12), 0))
        izquierda = bloque(cuerpo, width=px(280))
        izquierda.pack(side="left", fill="y", padx=(0, px(14)))
        izquierda.pack_propagate(False)
        etiqueta(izquierda, "Biblioteca  ·  clic para añadir", 14, LETRA, True).pack(anchor="w", pady=(0, px(7)))
        self.lista = lista = tk.Listbox(izquierda, bg=FONDO, fg=LETRA, selectbackground=ALTO, selectforeground=MENTA,
                           font=fuente(15), bd=0, highlightthickness=0, cursor="hand2", activestyle="none")
        scroll = ttk.Scrollbar(izquierda, command=lista.yview)
        scroll.pack(side="right", fill="y")
        lista.config(yscrollcommand=scroll.set)
        lista.pack(fill="both", expand=True)
        for p in self.opciones.values():
            if not any(c in p.nombre for c in ",;→\n"):
                lista.insert("end", p.nombre)
        lista.bind("<ButtonRelease-1>", lambda e: self.anadir(lista, e.y))
        lista.bind("<Button-3>", self.menu_biblioteca)
        der = bloque(cuerpo)
        der.pack(fill="both", expand=True)
        etiqueta(der, "Secuencia", 14, LETRA, True).pack(anchor="w", pady=(0, px(7)))
        self.lineas = self.texto(der, font=fuente(15), width=20, height=4)
        self.lineas.pack(fill="both", expand=True)
        self.lineas.bind("<<Modified>>", self.contar)
        self.contar()
        if anexar:
            self.lineas.focus_set()
        boton(self.pie, "Usar ejemplo", self.ejemplo, tam=13).pack(side="left")
        boton(self.pie, "Añadir imagen", self.importar, tam=13).pack(side="left", padx=px(8))
        boton(self.pie, "✂  Recortar", lambda: TransformadorImagen(self.panel, recibir=self.agregar_paso),
              tam=13).pack(side="left")

    def importar(self):
        return self.panel.elegir_png(self.importar_rutas, varios=True, recortar=self.recortar_uno)

    def recortar_uno(self, ruta):
        TransformadorImagen(self.panel, inicial=Path(ruta), recibir=self.agregar_paso, modo=recortes.LIBRE)

    def agregar_paso(self, paso):
        if paso is None:
            return
        if vision.sin_detalle(paso.imagen):
            return self.panel.informar("Imagen sin detalle", "El recorte necesita texto o un icono distinguible.")
        base = paso.nombre.translate(str.maketrans(",;→", "   ")).strip()[:180] or "Botón"
        nombre, n = base, 1
        while clave(nombre) in self.opciones:
            n += 1
            nombre = f"{base} ({n})"
        nuevo = replace(paso, nombre=nombre)
        self.opciones[clave(nombre)] = nuevo
        self.lista.insert("end", nombre)
        self.agregar_texto(nombre)
        self.lista.see("end")

    def importar_rutas(self, rutas):
        if not rutas:
            return
        if len(rutas) == 1:
            ruta = Path(rutas[0])
            try:
                img = leer_png(ruta)
            except (OSError, ValueError, cv.error):
                return self.recortar_uno(ruta)
            if vision.sin_detalle(img):
                return self.panel.informar("Revisa la imagen", f"El botón {ruta.name} no tiene suficiente detalle.")
            h, w = img.shape[:2]
            return self.agregar_paso(Paso(ruta.stem, img, (w//2, h//2)))
        nuevos = {}
        try:
            for ruta in rutas:
                ruta = Path(ruta)
                try:
                    img = leer_png(ruta)
                    h, w = img.shape[:2]
                    punto = (w//2, h//2)
                except (OSError, ValueError, cv.error):
                    paso_adapt, _ = recortes.adaptar_imagen(ruta, recortes.LIBRE)
                    img, punto = paso_adapt.imagen, paso_adapt.punto
                if vision.sin_detalle(img):
                    raise ValueError(f"El botón {ruta.name} no tiene suficiente detalle.")
                base = ruta.stem.translate(str.maketrans(",;→", "   ")).strip()[:180] or "Botón"
                nombre, n = base, 1
                while clave(nombre) in self.opciones or clave(nombre) in nuevos:
                    n += 1
                    nombre = f"{base} ({n})"
                nuevos[clave(nombre)] = Paso(nombre, img, punto)
        except (OSError, ValueError, cv.error) as exc:
            return self.panel.informar("Revisa las imágenes", str(exc))
        self.opciones.update(nuevos)
        for paso in nuevos.values():
            self.lista.insert("end", paso.nombre)
            self.agregar_texto(paso.nombre)
        self.lista.see("end")

    def recibir_archivos(self, rutas):
        imagenes = [p for p in rutas if recortes.es_imagen_soportada(p)]
        if not imagenes:
            return self.panel.informar("Formato no admitido", "Arrastra imágenes PNG, JPG, WebP o BMP.")
        self.importar_rutas(imagenes)

    def menu_biblioteca(self, event):
        i = self.lista.nearest(event.y)
        if i < 0 or not self.lista.bbox(i):
            return
        self.lista.selection_clear(0, "end")
        self.lista.selection_set(i)
        nombre = self.lista.get(i)
        paso = self.opciones.get(clave(nombre))
        m = menu_contextual(self.lista)
        m.add_command(label="Añadir a la secuencia", command=lambda: self.agregar_texto(nombre))
        if paso is not None and paso.imagen is not None:
            m.add_command(
                label="✂  Recortar / adaptar copia…",
                command=lambda: TransformadorImagen(self.panel, inicial=paso, recibir=self.agregar_paso,
                                                    modo=recortes.LIBRE))
        abrir_menu(m, event.x_root, event.y_root)

    def ejemplo(self):
        self.agregar_texto("Consultar\nImprimir certificado\nContinuar")
        if not self.nombre.get().strip():
            self.nombre.set("Mis tres botones")

    def agregar_texto(self, s):
        prefijo = "\n" if self.lineas.get("1.0", "end-1c") else ""
        self.lineas.insert("end", prefijo + s)
        self.lineas.see("end")

    def anadir(self, lista, y):
        i = lista.nearest(y)
        if i >= 0 and lista.bbox(i) and y < sum(lista.bbox(i)[1::2]):
            self.agregar_texto(lista.get(i))

    def pasos(self):
        return secuencia(self.lineas.get("1.0", "end-1c"), self.opciones)

    def contar(self, *_):
        self.lineas.edit_modified(False)
        pasos = self.pasos()
        faltan = sum(p.tipo == "aprender" for p in pasos)
        texto = f"{len(pasos)} pasos   ·   {faltan} por enseñar con F8 en la primera ejecución"
        if not pasos:
            texto = "Puedes empezar sin botones y usar + Paso." if not self.anexar else "Se insertarán después de la fila seleccionada."
        self.resumen.config(text=texto, fg=ORO if faltan else MENTA)

    def resultado(self):
        pasos = self.pasos()
        if not self.anexar:
            return Rutina(self.nombre.get().strip(), pasos), 0
        if not pasos:
            raise ValueError("Escribe al menos un botón.")
        r = self.panel.borrador()
        idx = min(self.panel.indice+1, len(r.pasos))
        r.pasos[idx:idx] = pasos
        return r, idx


class EditorPaso(VistaEditor):
    def __init__(self, panel, nuevo=False, punto=None):
        self.nuevo = nuevo
        self.idx = min(panel.indice+1, len(panel.rutina.pasos)) if nuevo else panel.indice
        self.base = Paso("", tipo="aprender") if nuevo else replace(panel.rutina.pasos[self.idx])
        super().__init__(panel, "Añadir paso" if nuevo else "Editar paso", 720, 640, "Guardar paso")
        self.etapa.config(text=f"PASO  {self.idx+1:02}")
        p = self.base
        self.nombre = tk.StringVar(value=p.nombre)
        self.accion = tk.StringVar(value=TIPOS[p.tipo])
        self.segundos = tk.StringVar(value=str(p.espera))
        self.contenido = tk.StringVar(value=p.texto)
        self.x, self.y = tk.StringVar(), tk.StringVar()
        self.dx = tk.StringVar(value=str(p.destino[0]) if p.destino else "")
        self.dy = tk.StringVar(value=str(p.destino[1]) if p.destino else "")
        self.modo = p.tipo
        self._cargando = False
        etiqueta(self.area, "Nombre o instrucción de la pausa", 14, LETRA, True).pack(anchor="w")
        entrada = campo(self.area, self.nombre)
        entrada.pack(fill="x", pady=(px(4), px(12)))
        entrada.focus_set()
        fila = bloque(self.area)
        fila.pack(fill="x")
        etiqueta(fila, "Acción", 14, LETRA, True).pack(side="left")
        self.combo = ttk.Combobox(fila, textvariable=self.accion, state="readonly", width=16,
                                  values=list(TIPOS.values()), font=fuente(14))
        self.combo.pack(side="left", padx=px(10))
        self.combo.bind("<<ComboboxSelected>>", self.cambiar)
        self.entrada_tiempo = campo(fila, self.segundos, width=5)
        self.demora = ttk.Combobox(fila, state="readonly", width=17, font=fuente(14),
                                    values=("Aleatoria · 1–2,5 s", "Fija (s)"))
        self.demora.current(0 if p.espera_aleatoria else 1)
        self.demora.bind("<<ComboboxSelected>>", self.mostrar_demora)
        self.demora.pack(side="right")
        self.etiqueta_demora = etiqueta(fila, "Espera", 14, LETRA, True)
        self.etiqueta_demora.pack(side="right", padx=px(8))
        barra = bloque(self.area)
        barra.pack(fill="x", pady=(px(12), px(8)))
        etiqueta(barra, "Botón y punto de clic (arrastra una imagen aquí)", 14, LETRA, True).pack(side="left")
        boton(barra, "Capturar F8", self.capturar, tam=13, padx=10, pady=6).pack(side="right")
        boton(barra, "✂  Recortar", self.abrir_recorte_actual, tam=13, padx=10, pady=6).pack(side="right", padx=px(6))
        boton(barra, "Cargar imagen", self.importar, tam=13, padx=10, pady=6).pack(side="right")
        self.lienzo = tk.Canvas(self.area, width=px(672), height=px(148), bg=FONDO, highlightthickness=0)
        self.lienzo.pack()
        self.lienzo.bind("<Button-1>", self.marcar)
        self.lienzo.bind("<Button-3>", self.menu_lienzo)
        xy = bloque(self.area)
        xy.pack(fill="x", pady=(px(10), px(6)))
        self.campos = []
        for titulo, var in (("X", self.x), ("Y", self.y)):
            etiqueta(xy, titulo, 14, SUAVE, True).pack(side="left", padx=(0, px(7)))
            e = campo(xy, var, width=6)
            e.pack(side="left", padx=(0, px(15)))
            self.campos.append(e)
            var.trace_add("write", self.actualizar)
        self.info = etiqueta(xy, "", 13, SUAVE)
        self.info.pack(side="left")
        self.centro = boton(xy, "Centrar", self.centrar, tam=13, pady=6)
        self.centro.pack(side="right")

        self.fila_destino = bloque(self.area)
        etiqueta(self.fila_destino, "Soltar en", 14, LETRA, True).pack(side="left", padx=(0, px(10)))
        etiqueta(self.fila_destino, "X", 14, SUAVE, True).pack(side="left", padx=(0, px(6)))
        campo(self.fila_destino, self.dx, width=6).pack(side="left", padx=(0, px(14)))
        etiqueta(self.fila_destino, "Y", 14, SUAVE, True).pack(side="left", padx=(0, px(6)))
        campo(self.fila_destino, self.dy, width=6).pack(side="left", padx=(0, px(14)))
        boton(self.fila_destino, "Capturar destino (F8)", self.capturar_destino, tam=13, pady=6).pack(side="right")

        self.fila_tecla = bloque(self.area)
        etiqueta(self.fila_tecla, "Tecla / atajo", 14, LETRA, True).pack(side="left")
        self.combo_tecla = ttk.Combobox(self.fila_tecla, state="readonly", width=28, font=fuente(14),
                                        values=list(TECLAS.values()))
        self.combo_tecla.set(TECLAS[p.tecla])
        self.combo_tecla.pack(side="left", padx=px(10))

        self.fila_texto = bloque(self.area)
        etiqueta(self.fila_texto, "Escritura", 14, LETRA, True).pack(side="left")
        self.escritura = ttk.Combobox(self.fila_texto, state="readonly", width=21, font=fuente(14),
                                      values=list(ESCRITURAS.values()))
        self.escritura.set(ESCRITURAS[p.escritura])
        self.escritura.pack(side="left", padx=px(10))
        self.texto_libre = campo(self.fila_texto, self.contenido)
        self.ayuda = etiqueta(self.area, "", 14, SUAVE, anchor="w", justify="left", wraplength=px(665))
        self.ayuda.pack(fill="x", pady=(px(6), 0))
        self.mostrar(punto)

    def cambiar(self, *_):
        if self.modo in VISUALES:
            try:
                self.base.punto = self.coordenadas()
            except ValueError:
                pass
        elif self.modo == "punto":
            try:
                self.base.posicion = self.coordenadas()
            except ValueError:
                pass
        self.modo = list(TIPOS)[self.combo.current()]
        self.mostrar()

    def mostrar_demora(self, *_):
        self.entrada_tiempo.pack_forget()
        self.demora.pack_forget()
        self.etiqueta_demora.pack_forget()
        if self.modo == "pausa":
            return
        if self.modo == "espera" or self.demora.current() == 1:
            self.entrada_tiempo.pack(side="right", padx=(px(6), 0))
        if self.modo != "espera":
            self.demora.pack(side="right")
        self.etiqueta_demora.config(text="Duración (s)" if self.modo == "espera" else "Espera")
        self.etiqueta_demora.pack(side="right", padx=px(8))

    def mostrar(self, punto=None):
        t = self.modo
        p = self.base
        visual = t in VISUALES and p.imagen is not None
        fijo = t == "punto"
        pos = punto if punto is not None else (p.posicion or (0, 0)) if fijo else p.punto
        self.poner(pos)
        for e in self.campos:
            e.config(state="normal" if visual or fijo else "disabled")
        self.mostrar_demora()
        self.fila_texto.pack_forget()
        self.texto_libre.pack_forget()
        self.fila_destino.pack_forget()
        self.fila_tecla.pack_forget()
        if t in ("texto", "ruc"):
            self.fila_texto.pack(before=self.ayuda, fill="x", pady=(px(4), 0))
        if t == "texto":
            self.texto_libre.pack(side="left", fill="x", expand=True)
        if t == "arrastrar":
            self.fila_destino.pack(before=self.ayuda, fill="x", pady=(px(4), 0))
        if t == "tecla":
            self.fila_tecla.pack(before=self.ayuda, fill="x", pady=(px(4), 0))
        self.centro.config(state="normal" if visual else "disabled")
        self.lienzo.config(cursor="crosshair" if visual else "arrow")
        notas = {
            "pausa": "El programa te muestra la instrucción y espera F8 para continuar. Puedes guardar archivos manualmente sin que se detenga.",
            "espera": "El programa espera los segundos indicados y pasa al siguiente paso sin hacer clic.",
            "aprender": "En la primera ejecución señala el botón y pulsa F8. Confirma con F8 para guardar el recorte y reutilizarlo.",
            "punto": "Coordenadas desde la esquina superior izquierda de la ventana o pantalla. F8 confirma siempre. Usa Capturar F8 para leerlas.",
            "radio": "Omite el clic si el centro ya es azul. Se diseñó para el selector R.U.C.",
            "ruc": "F8 confirma el clic y la escritura del RUC introducido en el panel.",
            "texto": "Escribe arriba una línea sin contraseñas. Se guarda en el JSON. F8 confirma el clic y la escritura.",
            "guardar": "Solicita confirmación con F8 incluso en una rutina automática.",
            "clic": "Haz clic en la imagen para ajustar el punto o escribe X e Y. El bot buscará el botón aunque cambie de lugar.",
            "doble_clic": "Realiza un doble clic izquierdo sobre el icono o elemento (útil en Explorador de archivos y Escritorio).",
            "clic_derecho": "Abre el menú contextual del elemento detectado con clic derecho.",
            "arrastrar": "Sujeta el elemento detectado, lo arrastra hasta las coordenadas «Soltar en» y suelta el botón izquierdo.",
            "tecla": "Envía la tecla o atajo elegido (por ejemplo Enter o Ctrl+S para confirmar un guardado).",
        }
        self.ayuda.config(text=notas[t])
        self.actualizar()

    def poner(self, punto):
        self._cargando = True
        self.x.set(str(punto[0]))
        self.y.set(str(punto[1]))
        self._cargando = False

    def coordenadas(self):
        try:
            return int(self.x.get()), int(self.y.get())
        except ValueError:
            raise ValueError("X e Y deben ser números enteros.") from None

    def destino_coordenadas(self):
        try:
            return int(self.dx.get()), int(self.dy.get())
        except ValueError:
            raise ValueError("El destino del arrastre requiere X e Y enteros. Usa «Capturar destino (F8)».") from None

    def actualizar(self, *_):
        if self._cargando:
            return
        img = self.base.imagen
        if self.modo in VISUALES and img is not None:
            h, w = img.shape[:2]
            try:
                x, y = self.coordenadas()
            except ValueError:
                x, y = -1, -1
            if 0 <= x < w and 0 <= y < h:
                objetivo(self.lienzo, (img, (x, y)), 4)
                self.info.config(text=f"Recorte de {w} × {h} px", fg=SUAVE)
            else:
                self.info.config(text=f"Usa X 0…{w-1} e Y 0…{h-1}", fg=ORO)
            return
        titulos = {"aprender": "Se enseñará al ejecutar", "punto": "Punto fijo en la ventana",
                   "pausa": "Ⅱ   Pausa manual", "espera": "Espera sin clic",
                   "tecla": "⌨   Enviar tecla / atajo"}
        objetivo(self.lienzo, None, vacio=titulos.get(self.modo, "Captura un botón, recorta o arrastra una imagen"))
        self.info.config(text="Ventana / pantalla · px" if self.modo == "punto" else "Sin recorte", fg=SUAVE)

    def marcar(self, event):
        par = punto_canvas(self.lienzo, event.x, event.y)
        if par is not None:
            self.poner(par)
            self.actualizar()

    def menu_lienzo(self, event):
        m = menu_contextual(self.lienzo)
        m.add_command(label="✂  Recortar / transformar imagen…", command=self.abrir_recorte_actual)
        m.add_command(label="Cargar imagen…", command=self.importar)
        m.add_command(label="Capturar con F8", command=self.capturar)
        if self.base.imagen is not None and self.modo in VISUALES:
            m.add_separator()
            m.add_command(label="Centrar punto de clic", command=self.centrar)
            m.add_command(label="Guardar imagen PNG…", command=self.exportar_imagen)
        abrir_menu(m, event.x_root, event.y_root)

    def exportar_imagen(self):
        if self.base.imagen is None:
            return
        ruta = filedialog.asksaveasfilename(
            title="Guardar imagen PNG (≤ 500×500 · ≤ 1 MB)",
            defaultextension=".png",
            initialfile=recortes.limpiar_nombre(self.nombre.get() or self.base.nombre) + ".png",
            filetypes=[("Imagen PNG", "*.png")],
        )
        if not ruta:
            return
        try:
            guardado, peso = recortes.guardar_en(replace(self.base, nombre=self.nombre.get().strip() or "imagen"), ruta)
            self.panel.estado(f"PNG guardado en {guardado.name} ({recortes.formato_peso(peso)}).")
        except (ValueError, OSError, cv.error) as exc:
            self.panel.informar("No se pudo guardar", str(exc))

    def centrar(self):
        h, w = self.base.imagen.shape[:2]
        self.poner((w//2, h//2))
        self.actualizar()

    def importar(self):
        return self.panel.elegir_png(self.importar_ruta, recortar=self.abrir_recorte_ruta)

    def abrir_recorte_ruta(self, ruta):
        TransformadorImagen(self.panel, inicial=Path(ruta), recibir=self.recibido, modo=recortes.LIBRE)

    def abrir_recorte_actual(self):
        inicial = self.base if self.base.imagen is not None else None
        modo = recortes.LIBRE if inicial is not None else recortes.CUADRADO
        TransformadorImagen(self.panel, inicial=inicial, recibir=self.recibido, modo=modo)

    def importar_ruta(self, ruta):
        if not ruta:
            return
        archivo = Path(ruta)
        try:
            img = leer_png(archivo)
        except (OSError, ValueError, cv.error):
            return self.abrir_recorte_ruta(archivo)
        h, w = img.shape[:2]
        self.recibido(Paso(archivo.stem, img, (w//2, h//2)))

    def recibir_archivos(self, rutas):
        imagenes = [p for p in rutas if recortes.es_imagen_soportada(p)]
        if not imagenes:
            return self.panel.informar("Formato no admitido", "Arrastra una imagen PNG, JPG, WebP o BMP.")
        self.importar_ruta(imagenes[0])

    def capturar(self):
        self.panel.retorno_captura = self.recibido
        self.panel.iniciar("capturar", solo_punto=self.modo == "punto",
                           escritorio=self.panel.escritorio.get(),
                           propia_hwnd=self.panel.hwnd_propio())

    def capturar_destino(self):
        self.panel.retorno_captura = self.recibir_destino
        self.panel.iniciar("capturar", solo_destino=True,
                           escritorio=self.panel.escritorio.get(),
                           propia_hwnd=self.panel.hwnd_propio())

    def recibir_destino(self, paso):
        if paso is None or paso.destino is None:
            return
        self.base.destino = paso.destino
        self.dx.set(str(paso.destino[0]))
        self.dy.set(str(paso.destino[1]))

    def recibido(self, paso):
        if paso is None:
            return
        if self.modo == "punto" and paso.posicion is not None:
            self.base.posicion = paso.posicion
        else:
            self.base.imagen, self.base.punto, self.base.posicion = paso.imagen, paso.punto, paso.posicion
            if self.modo not in VISUALES:
                self.modo = "clic"
                self.accion.set(TIPOS[self.modo])
        if not self.nombre.get().strip():
            self.nombre.set(paso.nombre)
        self.mostrar()

    def resultado(self):
        t = self.modo
        try:
            tiempo = float(self.segundos.get().replace(",", ".")) if t != "pausa" else 0
        except ValueError:
            raise ValueError("Escribe la espera en segundos, por ejemplo 0,75.") from None
        paso = Paso(self.nombre.get().strip(), tipo=t, espera=tiempo,
                    espera_aleatoria=self.demora.current() == 0)
        if t in ("ruc", "texto"):
            paso.escritura = list(ESCRITURAS)[self.escritura.current()]
        if t == "texto":
            paso.texto = self.contenido.get()
        if t == "tecla":
            paso.tecla = list(TECLAS)[self.combo_tecla.current()]
        if t in VISUALES:
            paso.imagen = self.base.imagen
            paso.punto = self.coordenadas()
            paso.posicion = self.base.posicion
            if paso.imagen is not None and vision.sin_detalle(paso.imagen):
                raise ValueError("El recorte necesita texto o un icono distinguible.")
        elif t == "punto":
            paso.posicion = self.coordenadas()
        if t == "arrastrar":
            paso.destino = self.destino_coordenadas()
        paso.validar()
        rutina = self.panel.borrador()
        if self.nuevo:
            rutina.pasos.insert(self.idx, paso)
        else:
            rutina.pasos[self.idx] = paso
        return rutina, self.idx


class EditorJSON(VistaEditor):
    def __init__(self, panel):
        self.base = panel.borrador()
        contenido = self.base.texto(True)
        super().__init__(panel, "Editar JSON", 770, 600, "Validar y guardar")
        self.etapa.config(text="VERSIÓN 2")
        etiqueta(self.area, "X e Y se escriben como [x, y]. Las imágenes se resuelven dentro de datos/imagenes.",
                 14, SUAVE).pack(anchor="w", pady=(0, px(8)))
        fila = bloque(self.area)
        fila.pack(fill="both", expand=True)
        self.codigo = self.texto(fila, font=("Consolas", -px(14)), width=10, height=10, wrap="char")
        scroll = ttk.Scrollbar(fila, command=self.codigo.yview)
        scroll.pack(side="right", fill="y")
        self.codigo.config(yscrollcommand=scroll.set)
        self.codigo.pack(fill="both", expand=True)
        self.codigo.insert("1.0", contenido)
        self.codigo.edit_reset()
        self.codigo.focus_set()
        self.nombre_archivo = self.base.archivo.name if self.base.archivo else "Se guardará como una copia."
        etiqueta(self.pie, self.nombre_archivo, 12, SUAVE).pack(side="left")

    def resultado(self):
        return desde_texto(self.codigo.get("1.0", "end-1c"), self.base.archivo), self.panel.indice


class TransformadorImagen:
    """Recortador y conversor interactivo a PNG de hasta 500 × 500 px y ≤ 1 MB."""
    def __init__(self, panel, inicial=None, recibir=None, modo=None):
        self.panel = panel
        self.recibir = recibir
        self.recorte = None
        self.ultimo_paso = None
        self.ultimo_peso = 0
        self.mapa = None
        self.arrastre = None
        self._modo_inicial = modo or recortes.CUADRADO

        self.win = panel.tarjeta(940, 635, self.usar, controlador=self)
        self.area = bloque(self.win)
        self.area.pack(fill="both", expand=True, padx=px(22), pady=px(18))

        cab = bloque(self.area)
        cab.pack(fill="x", pady=(0, px(12)))
        etiqueta(cab, "Transformador de imagen", 21, LETRA, True).pack(side="left")
        etiqueta(cab, f"≤ {MAX_LADO} × {MAX_LADO} px  ·  ≤ 1 MB", 13, MENTA, True).pack(side="right")

        barra = bloque(self.area)
        barra.pack(fill="x", pady=(0, px(12)))
        boton(barra, "Abrir archivo…", self.abrir_archivo, tam=13, padx=12, pady=6).pack(side="left")
        self.botones_modo = {}
        for m in (recortes.CUADRADO, recortes.LIBRE, recortes.COMPLETA):
            b = boton(barra, m, lambda modo_=m: self.cambiar_modo(modo_), tam=13, padx=11, pady=6)
            b.pack(side="left", padx=(px(8), 0))
            self.botones_modo[m] = b
        boton(barra, "Reiniciar", self.reiniciar, tam=13, padx=10, pady=6).pack(side="right")
        boton(barra, "↻  Girar 90°", self.rotar, tam=13, padx=10, pady=6).pack(side="right", padx=(0, px(8)))

        pie = bloque(self.area)
        pie.pack(side="bottom", fill="x", pady=(px(12), 0))
        etiqueta(pie, "Arrastra la imagen aquí o mueve las esquinas del recuadro para recortar.",
                 13, SUAVE).pack(side="left")
        texto_ok = "Usar en el paso" if recibir else "Añadir como paso"
        self.btn_usar = boton(pie, texto_ok, self.usar, True, tam=14, padx=14, pady=8)
        self.btn_usar.pack(side="right")
        boton(pie, "Volver", panel.volver, tam=14, padx=14, pady=8).pack(side="right", padx=(0, px(10)))

        cuerpo = bloque(self.area)
        cuerpo.pack(fill="both", expand=True)

        self.lienzo = tk.Canvas(cuerpo, width=px(585), height=px(430), bg=FONDO,
                                highlightthickness=1, highlightbackground=LINEA, cursor="hand2")
        self.lienzo.pack(side="left", fill="both", expand=True, padx=(0, px(16)))
        self.lienzo.bind("<ButtonPress-1>", self.al_pulsar)
        self.lienzo.bind("<B1-Motion>", self.al_arrastrar)
        self.lienzo.bind("<ButtonRelease-1>", self.al_soltar)
        self.lienzo.bind("<Motion>", self.al_mover_cursor)
        self.lienzo.bind("<Configure>", lambda _: self.redibujar_base())

        der = bloque(cuerpo, PANEL, width=px(285))
        der.pack(side="right", fill="y")
        der.pack_propagate(False)

        etiqueta(der, "Nombre del archivo / paso", 13, LETRA, True).pack(anchor="w")
        self.nombre_var = tk.StringVar(value="imagen-500")
        campo(der, self.nombre_var).pack(fill="x", pady=(px(4), px(12)))

        etiqueta(der, "Vista final", 13, LETRA, True).pack(anchor="w", pady=(0, px(6)))
        self.vista_final = tk.Canvas(der, width=px(275), height=px(165), bg=FONDO,
                                     highlightthickness=1, highlightbackground=LINEA)
        self.vista_final.pack()

        self.info_orig = etiqueta(der, "Original: —", 13, SUAVE, anchor="w")
        self.info_orig.pack(fill="x", pady=(px(10), px(2)))
        self.info_salida = etiqueta(der, "Salida: —", 13, MENTA, True, anchor="w")
        self.info_salida.pack(fill="x", pady=px(2))
        self.info_peso = etiqueta(der, "Peso PNG: —", 13, MENTA, True, anchor="w")
        self.info_peso.pack(fill="x", pady=(px(2), px(12)))

        self.btn_guardar_como = boton(der, "Guardar PNG como…", self.guardar_como, False, 13, 12, 8)
        self.btn_guardar_como.pack(fill="x", pady=(0, px(8)))
        self.btn_plantillas = boton(der, "Guardar en plantillas", self.guardar_plantillas, False, 13, 12, 8)
        self.btn_plantillas.pack(fill="x")

        self.actualizar_botones_modo()
        if inicial is not None:
            self.cargar_inicial(inicial)
        else:
            self.dibujar_vacio()

    def cargar_inicial(self, inicial):
        try:
            if isinstance(inicial, Paso) and inicial.imagen is not None:
                self.recorte = recortes.Recorte.de_paso(inicial)
                if self._modo_inicial != self.recorte.modo:
                    self.recorte.reiniciar(self._modo_inicial)
            else:
                self.recorte = recortes.Recorte.de_archivo(Path(inicial), self._modo_inicial)
        except (ValueError, OSError) as exc:
            self.recorte = None
            self.dibujar_vacio()
            return self.panel.informar("No se pudo abrir la imagen", str(exc))
        self.nombre_var.set(self.recorte.nombre or "imagen-500")
        self.actualizar_botones_modo()
        self.redibujar_base()
        self.actualizar_resultado()

    def abrir_archivo(self):
        ruta = filedialog.askopenfilename(
            title="Elegir imagen para recortar (PNG, JPG, WebP, BMP)",
            filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.webp *.bmp")],
        )
        if ruta:
            self.cargar_inicial(Path(ruta))

    def recibir_archivos(self, rutas):
        imagenes = [p for p in rutas if recortes.es_imagen_soportada(p)]
        if not imagenes:
            return self.panel.informar("Formato no admitido", "Arrastra una imagen PNG, JPG, WebP o BMP.")
        self.cargar_inicial(imagenes[0])

    def cambiar_modo(self, modo):
        self._modo_inicial = modo
        if self.recorte is not None:
            self.recorte.reiniciar(modo)
            self.dibujar_caja()
            self.actualizar_resultado()
        self.actualizar_botones_modo()

    def actualizar_botones_modo(self):
        activo = self.recorte.modo if self.recorte else self._modo_inicial
        for m, b in self.botones_modo.items():
            if m == activo:
                b.config(bg=MENTA, fg=TINTA, activebackground="#86f5de", activeforeground=TINTA)
                b.bind("<Enter>", lambda _, btn=b: btn.configure(bg="#86f5de"))
                b.bind("<Leave>", lambda _, btn=b: btn.configure(bg=MENTA))
            else:
                b.config(bg=ALTO, fg=LETRA, activebackground="#2b3d53", activeforeground=LETRA)
                b.bind("<Enter>", lambda _, btn=b: btn.configure(bg="#2b3d53"))
                b.bind("<Leave>", lambda _, btn=b: btn.configure(bg=ALTO))

    def rotar(self):
        if not self.recorte:
            return
        self.recorte.rotar(True)
        self.redibujar_base()
        self.actualizar_resultado()

    def reiniciar(self):
        if not self.recorte:
            return
        self.recorte.reiniciar(self.recorte.modo)
        self.dibujar_caja()
        self.actualizar_resultado()

    def dibujar_vacio(self):
        self.mapa = None
        self.ultimo_paso = None
        self.lienzo.delete("all")
        w = max(self.lienzo.winfo_width(), px(585))
        h = max(self.lienzo.winfo_height(), px(430))
        m = px(28)
        self.lienzo.create_rectangle(m, m, w-m, h-m, outline=LINEA, width=2, dash=(6, 5))
        self.lienzo.create_text(w//2, h//2 - px(16), text="Arrastra una imagen aquí",
                                fill=MENTA, font=fuente(19, True))
        self.lienzo.create_text(w//2, h//2 + px(18),
                                text="PNG, JPG, WebP o BMP · o haz clic para abrir un archivo",
                                fill=SUAVE, font=fuente(14))
        self.vista_final.delete("all")
        self.vista_final.create_text(px(137), px(82), text="Sin imagen", fill=SUAVE, font=fuente(13))
        self.info_orig.config(text="Original: —")
        self.info_salida.config(text="Salida: —", fg=SUAVE)
        self.info_peso.config(text="Peso PNG: —", fg=SUAVE)
        for btn in (self.btn_usar, self.btn_guardar_como, self.btn_plantillas):
            btn.config(state="disabled")

    def redibujar_base(self):
        if not self.recorte:
            return self.dibujar_vacio()
        w = max(self.lienzo.winfo_width(), px(585))
        h = max(self.lienzo.winfo_height(), px(430))
        iw, ih = self.recorte.imagen.size
        escala = min((w - px(24)) / iw, (h - px(24)) / ih)
        self.lienzo.delete("all")
        self.lienzo.foto_base = foto_pil(self.recorte.imagen, escala)
        cw, ch = self.lienzo.foto_base.width(), self.lienzo.foto_base.height()
        ox, oy = (w - cw) // 2, (h - ch) // 2
        self.mapa = (ox, oy, cw, ch, iw, ih)
        self.lienzo.create_image(ox, oy, anchor="nw", image=self.lienzo.foto_base, tags="base")
        self.info_orig.config(text=f"Original: {iw} × {ih} px")
        for btn in (self.btn_usar, self.btn_guardar_como, self.btn_plantillas):
            btn.config(state="normal")
        self.dibujar_caja()

    def _caja_canvas(self):
        ox, oy, cw, ch, iw, ih = self.mapa
        a, b, x, y = self.recorte.caja
        return ox + a*cw/iw, oy + b*ch/ih, ox + x*cw/iw, oy + y*ch/ih

    def _a_imagen(self, cx, cy):
        ox, oy, cw, ch, iw, ih = self.mapa
        ix = round((cx - ox) * iw / cw)
        iy = round((cy - oy) * ih / ch)
        return recortes.limitar(ix, 0, iw), recortes.limitar(iy, 0, ih)

    def _esquina_cerca(self, cx, cy):
        if not self.mapa or not self.recorte or self.recorte.modo == recortes.COMPLETA:
            return None
        x0, y0, x1, y1 = self._caja_canvas()
        tol = px(12)
        for nombre, (hx, hy) in (("nw", (x0, y0)), ("ne", (x1, y0)), ("sw", (x0, y1)), ("se", (x1, y1))):
            if abs(cx - hx) <= tol and abs(cy - hy) <= tol:
                return nombre
        return None

    def dibujar_caja(self):
        if not self.mapa or not self.recorte:
            return
        self.lienzo.delete("sel")
        ox, oy, cw, ch, _, _ = self.mapa
        x0, y0, x1, y1 = self._caja_canvas()
        # Sombrear el área exterior al recorte.
        for rect in ((ox, oy, ox+cw, y0), (ox, y1, ox+cw, oy+ch),
                     (ox, y0, x0, y1), (x1, y0, ox+cw, y1)):
            if rect[2] > rect[0] and rect[3] > rect[1]:
                self.lienzo.create_rectangle(*rect, fill="#05080f", stipple="gray50", width=0, tags="sel")
        self.lienzo.create_rectangle(x0, y0, x1, y1, outline=MENTA, width=2, tags="sel")
        # Guías de tercios para encuadrar cómodamente rostros o botones.
        for k in (1, 2):
            gx = x0 + (x1 - x0) * k / 3
            gy = y0 + (y1 - y0) * k / 3
            self.lienzo.create_line(gx, y0, gx, y1, fill=MENTA, stipple="gray25", tags="sel")
            self.lienzo.create_line(x0, gy, x1, gy, fill=MENTA, stipple="gray25", tags="sel")
        if self.recorte.modo != recortes.COMPLETA:
            r_ = px(5)
            for hx, hy in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
                self.lienzo.create_rectangle(hx-r_, hy-r_, hx+r_, hy+r_,
                                             fill=MENTA, outline=FONDO, width=1, tags="sel")
        tw, th = self.recorte.tamano_salida()
        self.info_salida.config(text=f"Salida: {tw} × {th} px  ·  ✓ ≤ {MAX_LADO}×{MAX_LADO}", fg=MENTA)

    def al_mover_cursor(self, e):
        if not self.recorte or not self.mapa:
            self.lienzo.config(cursor="hand2")
            return
        if self.recorte.modo == recortes.COMPLETA:
            self.lienzo.config(cursor="arrow")
            return
        esq = self._esquina_cerca(e.x, e.y)
        if esq:
            cursores = {"nw": "size_nw_se", "se": "size_nw_se", "ne": "size_ne_sw", "sw": "size_ne_sw"}
            self.lienzo.config(cursor=cursores[esq])
            return
        x0, y0, x1, y1 = self._caja_canvas()
        self.lienzo.config(cursor="fleur" if x0 <= e.x <= x1 and y0 <= e.y <= y1 else "crosshair")

    def al_pulsar(self, e):
        if not self.recorte or not self.mapa:
            return self.abrir_archivo()
        if self.recorte.modo == recortes.COMPLETA:
            return
        esq = self._esquina_cerca(e.x, e.y)
        if esq:
            self.arrastre = ("esquina", esq)
            return
        ix, iy = self._a_imagen(e.x, e.y)
        x0, y0, x1, y1 = self._caja_canvas()
        if x0 <= e.x <= x1 and y0 <= e.y <= y1:
            self.arrastre = ("mover", self.recorte.caja, ix, iy)
        else:
            self.arrastre = ("nuevo", (ix, iy))
            self.recorte.seleccionar((ix, iy), (ix+1, iy+1))
            self.dibujar_caja()

    def al_arrastrar(self, e):
        if not self.arrastre or not self.recorte or not self.mapa:
            return
        ix, iy = self._a_imagen(e.x, e.y)
        tipo = self.arrastre[0]
        if tipo == "esquina":
            self.recorte.redimensionar_esquina(self.arrastre[1], ix, iy)
        elif tipo == "mover":
            _, caja0, sx, sy = self.arrastre
            self.recorte.mover(caja0, ix - sx, iy - sy)
        else:
            self.recorte.seleccionar(self.arrastre[1], (ix, iy))
        self.dibujar_caja()

    def al_soltar(self, _):
        if self.arrastre:
            self.arrastre = None
            self.actualizar_resultado()

    def actualizar_resultado(self):
        if not self.recorte:
            return
        try:
            self.recorte.nombre = self.nombre_var.get().strip() or "imagen"
            paso, raw = self.recorte.resultado_con_peso()
            self.ultimo_paso = paso
            self.ultimo_peso = len(raw)
        except (ValueError, OSError, cv.error) as exc:
            self.ultimo_paso = None
            self.info_salida.config(text=str(exc), fg=ORO)
            self.info_peso.config(text="Peso PNG: ajusta el recorte", fg=ORO)
            return
        h, w = paso.imagen.shape[:2]
        self.vista_final.delete("all")
        escala = min(px(255) / w, px(148) / h, 2)
        self.vista_final.foto = foto(paso.imagen, escala)
        self.vista_final.create_image(px(137), px(82), image=self.vista_final.foto)
        self.info_salida.config(text=f"Salida: {w} × {h} px  ·  ✓ ≤ {MAX_LADO}×{MAX_LADO}", fg=MENTA)
        ok_peso = self.ultimo_peso <= MAX_BYTES
        self.info_peso.config(
            text=f"Peso PNG: {recortes.formato_peso(self.ultimo_peso)}  ·  {'✓ ≤ 1 MB' if ok_peso else 'Supera 1 MB'}",
            fg=MENTA if ok_peso else ORO)

    def _paso_actual(self):
        if not self.recorte:
            raise ValueError("Primero carga o arrastra una imagen.")
        self.recorte.nombre = self.nombre_var.get().strip() or "imagen"
        paso, raw = self.recorte.resultado_con_peso()
        self.ultimo_paso, self.ultimo_peso = paso, len(raw)
        return paso

    def guardar_como(self):
        try:
            paso = self._paso_actual()
        except (ValueError, OSError, cv.error) as exc:
            return self.panel.informar("No se pudo preparar la imagen", str(exc))
        ruta = filedialog.asksaveasfilename(
            title="Guardar imagen transformada (≤ 500×500 · ≤ 1 MB)",
            defaultextension=".png",
            initialfile=recortes.limpiar_nombre(paso.nombre) + ".png",
            filetypes=[("Imagen PNG", "*.png")],
        )
        if not ruta:
            return
        try:
            guardado, peso = recortes.guardar_en(paso, ruta)
        except (ValueError, OSError, cv.error) as exc:
            return self.panel.informar("No se pudo guardar", str(exc))
        h, w = paso.imagen.shape[:2]
        self.panel.estado(f"Guardado: {guardado.name} ({w}×{h} px · {recortes.formato_peso(peso)}).")

    def guardar_plantillas(self):
        try:
            paso = self._paso_actual()
            guardado, peso = recortes.exportar(paso, RECURSOS, paso.nombre)
        except (ValueError, OSError, cv.error) as exc:
            return self.panel.informar("No se pudo guardar en plantillas", str(exc))
        h, w = paso.imagen.shape[:2]
        self.panel.estado(f"Guardado en plantillas/{guardado.name} ({w}×{h} px · {recortes.formato_peso(peso)}).")

    def usar(self):
        try:
            paso = self._paso_actual()
        except (ValueError, OSError, cv.error) as exc:
            return self.panel.informar("Revisa el recorte", str(exc))
        if self.recibir:
            self.panel.volver()
            self.recibir(paso)
            return
        if vision.sin_detalle(paso.imagen):
            return self.panel.informar("Recorte sin detalle", "Para usarlo como botón necesita texto o un icono distinguible.")
        rutina = self.panel.borrador()
        idx = min(self.panel.indice + 1, len(rutina.pasos))
        rutina.pasos.insert(idx, paso)
        try:
            self.panel.persistir(rutina, idx)
        except (ValueError, OSError, cv.error) as exc:
            return self.panel.informar("No se pudo añadir el paso", str(exc))
        self.panel.volver()


class EditorSkill:
    """Crea o edita un Skill Markdown dentro de skills/ sin salir de la ventana única."""
    def __init__(self, panel, skill=None):
        self.panel = panel
        es_edicion = skill is not None and skill.archivo is not None
        self.base = skill if es_edicion else None
        titulo = "Editar Skill" if es_edicion else "Nuevo Skill (.MD)"
        self.win = panel.tarjeta(750, 615, self.guardar, controlador=self)
        area = bloque(self.win)
        area.pack(fill="both", expand=True, padx=px(24), pady=px(20))

        cab = bloque(area)
        cab.pack(fill="x", pady=(0, px(12)))
        etiqueta(cab, titulo, 21, LETRA, True).pack(side="left")
        etiqueta(cab, "SKILLS/*.MD", 13, MENTA, True).pack(side="right")

        pie = bloque(area)
        pie.pack(side="bottom", fill="x", pady=(px(12), 0))
        boton(pie, "Guardar Skill", self.guardar, True).pack(side="right")
        boton(pie, "Cancelar", panel.volver).pack(side="right", padx=px(10))
        etiqueta(pie, "El agente activa los skills según las palabras clave de tu instrucción.",
                 12, SUAVE).pack(side="left")

        self.nombre = tk.StringVar(value=skill.nombre if skill else "")
        self.descripcion = tk.StringVar(value=skill.descripcion if skill else "")
        self.claves = tk.StringVar(value=", ".join(skill.palabras_clave) if skill else "")
        self.activo = tk.BooleanVar(value=skill.activo if skill else True)
        self.rutina_var = tk.StringVar(value=skill.rutina if (skill and skill.rutina) else "(Ninguna)")

        etiqueta(area, "Nombre del skill", 13, LETRA, True).pack(anchor="w")
        ent = campo(area, self.nombre)
        ent.pack(fill="x", pady=(px(3), px(8)))
        ent.focus_set()

        etiqueta(area, "Descripción breve", 13, LETRA, True).pack(anchor="w")
        campo(area, self.descripcion).pack(fill="x", pady=(px(3), px(8)))

        fila = bloque(area)
        fila.pack(fill="x", pady=(0, px(8)))
        izq = bloque(fila)
        izq.pack(side="left", fill="x", expand=True, padx=(0, px(12)))
        etiqueta(izq, "Palabras clave (separadas por comas)", 13, LETRA, True).pack(anchor="w")
        campo(izq, self.claves).pack(fill="x", pady=(px(3), 0))

        der = bloque(fila, width=px(240))
        der.pack(side="right", fill="y")
        der.pack_propagate(False)
        etiqueta(der, "Rutina OpenCV vinculada", 13, LETRA, True).pack(anchor="w")
        nombres_r = ["(Ninguna)"] + [r_.nombre for r_ in panel.rutinas]
        ttk.Combobox(der, state="readonly", textvariable=self.rutina_var,
                     values=nombres_r, font=fuente(13)).pack(fill="x", pady=(px(3), 0))

        check(area, "Skill activo (disponible automáticamente para el agente)", self.activo).pack(anchor="w", pady=(0, px(6)))

        etiqueta(area, "Instrucciones / guía paso a paso para el agente", 13, LETRA, True).pack(anchor="w", pady=(0, px(4)))
        cont = bloque(area)
        cont.pack(fill="both", expand=True)
        self.instrucciones = tk.Text(cont, bg=FONDO, fg=LETRA, insertbackground=MENTA, selectbackground=ALTO,
                                     font=fuente(14), relief="flat", undo=True, wrap="word",
                                     padx=px(10), pady=px(8), highlightthickness=1,
                                     highlightbackground=LINEA, highlightcolor=MENTA)
        scroll = ttk.Scrollbar(cont, command=self.instrucciones.yview)
        scroll.pack(side="right", fill="y")
        self.instrucciones.config(yscrollcommand=scroll.set)
        self.instrucciones.pack(fill="both", expand=True)
        if skill:
            self.instrucciones.insert("1.0", skill.instrucciones)
        else:
            self.instrucciones.insert(
                "1.0",
                "1. Describe qué debe buscar o hacer el agente.\n"
                "2. Indica si debe guardar archivos en una carpeta C:\\... y verificar con `verificar_archivo`.\n",
            )

    def guardar(self):
        palabras = [c.strip() for c in self.claves.get().split(",") if c.strip()]
        rutina_txt = self.rutina_var.get().strip()
        if rutina_txt == "(Ninguna)":
            rutina_txt = ""
        nuevo = sk.Skill(
            slug=self.base.slug if self.base else sk.slug_seguro(self.nombre.get()),
            nombre=self.nombre.get().strip(),
            descripcion=self.descripcion.get().strip(),
            palabras_clave=palabras,
            instrucciones=self.instrucciones.get("1.0", "end-1c").strip(),
            activo=self.activo.get(),
            rutina=rutina_txt,
            archivo=self.base.archivo if self.base else None,
        )
        try:
            guardado = sk.guardar_skill(nuevo)
        except (ValueError, OSError) as exc:
            return self.panel.informar("Revisa el Skill", str(exc))
        self.panel.volver()
        self.panel.recargar_skills(guardado.slug)
        self.panel.estado(f"Skill «{guardado.nombre}» guardado en skills/{guardado.slug}.md.")
