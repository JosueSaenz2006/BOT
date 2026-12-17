"""Editores visuales de pasos y secuencias. Se guardan solo al confirmar."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from dataclasses import replace
from pathlib import Path

import cv2 as cv
import vision
from rutinas import (RECURSOS, TIPOS, VISUALES, ESCRITURAS, Paso, Rutina, leer_png,
                     catalogo, clave, secuencia, desde_texto)
from estilo import (FONDO, PANEL, ALTO, LETRA, SUAVE, MENTA, ORO, px, fuente, bloque,
                    etiqueta, boton, campo, objetivo, punto_canvas)


class Dialogo:
    def __init__(self, panel, titulo, ancho, alto, accion):
        self.panel = panel
        self.win = tk.Toplevel(panel.root, bg=PANEL)
        self.win.title(titulo)
        self.win.transient(panel.root)
        self.win.protocol("WM_DELETE_WINDOW", self.cancelar)
        self.win.bind("<Escape>", lambda _: self.cancelar())
        w, h = px(ancho), px(alto)
        x = max(0, (self.win.winfo_screenwidth()-w)//2)
        y = max(0, (self.win.winfo_screenheight()-h)//2-20)
        self.win.geometry(f"{w}x{h}+{x}+{y}")
        self.win.resizable(False, False)
        self.win.grab_set()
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
        self.win.bind("<Control-Return>", lambda _: self.aplicar())

    def cancelar(self):
        self.win.destroy()

    def aplicar(self):
        try:
            rutina, idx = self.resultado()
            self.panel.persistir(rutina, idx)
        except (ValueError, OSError, TypeError, cv.error, RecursionError) as exc:
            return messagebox.showwarning("Revisa los datos", str(exc)[:350], parent=self.win)
        self.win.destroy()

    def texto(self, parent, **kwargs):
        return tk.Text(parent, bg=FONDO, fg=LETRA, insertbackground=MENTA, selectbackground=ALTO,
                       relief="flat", undo=True, padx=px(10), pady=px(8), **kwargs)


class CrearRutina(Dialogo):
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
        etiqueta(self.area, "Escribe un botón por línea o sepáralos con comas. El orden será el de ejecución.",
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
        boton(self.pie, "Añadir PNG", self.importar, tam=13).pack(side="left", padx=px(8))

    def importar(self):
        rutas = filedialog.askopenfilenames(parent=self.win, initialdir=RECURSOS,
                                            title="Botones de VISION-bot", filetypes=[("Imagen PNG", "*.png")])
        if not rutas:
            return
        nuevos = {}
        try:
            for ruta in rutas:
                img = leer_png(ruta)
                if vision.sin_detalle(img):
                    raise ValueError(f"El botón {Path(ruta).name} no tiene suficiente detalle.")
                h, w = img.shape[:2]
                base = Path(ruta).stem.translate(str.maketrans(",;→", "   ")).strip()[:180] or "Botón"
                nombre, n = base, 1
                while clave(nombre) in self.opciones or clave(nombre) in nuevos:
                    n += 1
                    nombre = f"{base} ({n})"
                nuevos[clave(nombre)] = Paso(nombre, img, (w//2, h//2))
        except (OSError, ValueError, cv.error) as exc:
            return messagebox.showwarning("Revisa los PNG", str(exc), parent=self.win)
        self.opciones.update(nuevos)
        for paso in nuevos.values():
            self.lista.insert("end", paso.nombre)
            self.agregar_texto(paso.nombre)
        self.lista.see("end")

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


class EditorPaso(Dialogo):
    def __init__(self, panel, nuevo=False, punto=None):
        self.nuevo = nuevo
        self.idx = min(panel.indice+1, len(panel.rutina.pasos)) if nuevo else panel.indice
        self.base = Paso("", tipo="aprender") if nuevo else replace(panel.rutina.pasos[self.idx])
        super().__init__(panel, "Añadir paso" if nuevo else "Editar paso", 680, 605, "Guardar paso")
        self.etapa.config(text=f"PASO  {self.idx+1:02}")
        p = self.base
        self.nombre = tk.StringVar(value=p.nombre)
        self.accion = tk.StringVar(value=TIPOS[p.tipo])
        self.segundos = tk.StringVar(value=str(p.espera))
        self.contenido = tk.StringVar(value=p.texto)
        self.x, self.y = tk.StringVar(), tk.StringVar()
        self.modo = p.tipo
        self._cargando = False
        etiqueta(self.area, "Nombre o instrucción de la pausa", 14, LETRA, True).pack(anchor="w")
        entrada = campo(self.area, self.nombre)
        entrada.pack(fill="x", pady=(px(4), px(12)))
        entrada.focus_set()
        fila = bloque(self.area)
        fila.pack(fill="x")
        etiqueta(fila, "Acción", 14, LETRA, True).pack(side="left")
        self.combo = ttk.Combobox(fila, textvariable=self.accion, state="readonly", width=17,
                                  values=list(TIPOS.values()), font=fuente(14))
        self.combo.pack(side="left", padx=px(12))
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
        barra.pack(fill="x", pady=(px(14), px(8)))
        etiqueta(barra, "Botón y punto de clic", 15, LETRA, True).pack(side="left")
        boton(barra, "Capturar con F8", self.capturar, tam=13, pady=6).pack(side="right")
        boton(barra, "Cargar PNG", self.importar, tam=13, pady=6).pack(side="right", padx=px(8))
        self.lienzo = tk.Canvas(self.area, width=px(632), height=px(150), bg=FONDO, highlightthickness=0)
        self.lienzo.pack()
        self.lienzo.bind("<Button-1>", self.marcar)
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
        self.fila_texto = bloque(self.area)
        etiqueta(self.fila_texto, "Escritura", 14, LETRA, True).pack(side="left")
        self.escritura = ttk.Combobox(self.fila_texto, state="readonly", width=21, font=fuente(14),
                                      values=list(ESCRITURAS.values()))
        self.escritura.set(ESCRITURAS[p.escritura])
        self.escritura.pack(side="left", padx=px(10))
        self.texto_libre = campo(self.fila_texto, self.contenido)
        self.ayuda = etiqueta(self.area, "", 14, SUAVE, anchor="w", justify="left", wraplength=px(625))
        self.ayuda.pack(fill="x", pady=(px(5), 0))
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
        if t in ("texto", "ruc"):
            self.fila_texto.pack(before=self.ayuda, fill="x")
        if t == "texto":
            self.texto_libre.pack(side="left", fill="x", expand=True)
        self.centro.config(state="normal" if visual else "disabled")
        self.lienzo.config(cursor="crosshair" if visual else "arrow")
        notas = {
            "pausa": "El programa te muestra la instrucción y espera F8 para continuar.",
            "espera": "El programa espera los segundos indicados y pasa al siguiente paso sin hacer clic.",
            "aprender": "En la primera ejecución señala el botón y pulsa F8. Confirma con F8 para guardar el recorte y reutilizarlo.",
            "punto": "Coordenadas desde la esquina superior izquierda del área cliente de la ventana. F8 confirma siempre. Usa Capturar para leer la posición.",
            "radio": "Omite el clic si el centro ya es azul. Se diseñó para el selector R.U.C.",
            "ruc": "F8 confirma el clic y la escritura del RUC introducido en el panel.",
            "texto": "Escribe arriba una línea sin contraseñas. Se guarda en el JSON. F8 confirma el clic y la escritura.",
            "guardar": "Solicita confirmación con F8 incluso en una rutina automática.",
            "clic": "Haz clic en la imagen para ajustar el punto o escribe X e Y. El bot buscará el botón aunque cambie de lugar."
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
                   "pausa": "Ⅱ   Pausa manual", "espera": "Espera sin clic"}
        objetivo(self.lienzo, None, vacio=titulos.get(self.modo, "Captura un botón o carga un PNG"))
        self.info.config(text="Ventana · píxeles" if self.modo == "punto" else "Sin recorte", fg=SUAVE)

    def marcar(self, event):
        par = punto_canvas(self.lienzo, event.x, event.y)
        if par is not None:
            self.poner(par)
            self.actualizar()

    def centrar(self):
        h, w = self.base.imagen.shape[:2]
        self.poner((w//2, h//2))
        self.actualizar()

    def importar(self):
        ruta = filedialog.askopenfilename(parent=self.win, initialdir=RECURSOS,
                                          title="Recorte dentro de VISION-bot", filetypes=[("Imagen PNG", "*.png")])
        if not ruta:
            return
        try:
            img = leer_png(Path(ruta))
        except (OSError, ValueError, cv.error) as exc:
            return messagebox.showwarning("PNG", str(exc), parent=self.win)
        h, w = img.shape[:2]
        self.recibido(Paso(Path(ruta).stem, img, (w//2, h//2)))

    def capturar(self):
        self.win.grab_release()
        self.win.withdraw()
        self.panel.retorno_captura = self.recibido
        self.panel.iniciar("capturar", solo_punto=self.modo == "punto")

    def recibido(self, paso):
        self.win.deiconify()
        self.win.lift()
        self.win.grab_set()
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
        if t in VISUALES:
            paso.imagen = self.base.imagen
            paso.punto = self.coordenadas()
            paso.posicion = self.base.posicion
            if paso.imagen is not None and vision.sin_detalle(paso.imagen):
                raise ValueError("El recorte necesita texto o un icono distinguible.")
        elif t == "punto":
            paso.posicion = self.coordenadas()
        paso.validar()
        rutina = self.panel.borrador()
        if self.nuevo:
            rutina.pasos.insert(self.idx, paso)
        else:
            rutina.pasos[self.idx] = paso
        return rutina, self.idx


class EditorJSON(Dialogo):
    def __init__(self, panel):
        super().__init__(panel, "Editar JSON", 770, 600, "Validar y guardar")
        self.base = panel.borrador()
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
        self.codigo.insert("1.0", self.base.texto(True))
        self.codigo.edit_reset()
        self.codigo.focus_set()
        self.nombre_archivo = self.base.archivo.name if self.base.archivo else "Se guardará como una copia."
        etiqueta(self.pie, self.nombre_archivo, 12, SUAVE).pack(side="left")

    def resultado(self):
        return desde_texto(self.codigo.get("1.0", "end-1c"), self.base.archivo), self.panel.indice
