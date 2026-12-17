"""Panel nativo de Windows. Tk vive en el hilo principal y las sesiones en otro hilo."""
from dataclasses import replace
from queue import Queue, Empty
import threading
import tkinter as tk
from tkinter import ttk

import cv2 as cv

import vision
import asistente
import windows as win
from motor import Sesion, Detenido
from rutinas import ESCRITURAS, TIPOS, Rutina, Paso, consulta, practica, cargar, recordar, clave
import rutinas

import estilo
from estilo import (FONDO, PANEL, ALTO, LINEA, LETRA, SUAVE, MENTA, TINTA, AZUL, ORO, ROJO, SELEC,
                    px, fuente, bloque, etiqueta, boton, campo, check, foto, objetivo, insignia)
from edicion import EditorPaso, EditorJSON, CrearRutina
from navegacion import Navegacion


class VistaCompacta:
    """Durante una sesión externa se redimensiona la misma ventana de Tk."""
    def __init__(self, panel, pagina):
        self.root = root = panel.root
        self.anterior = root.state()
        self.titulo_anterior = root.title()
        self.minimo = root.minsize()
        self.encima = root.attributes("-topmost")
        if self.anterior != "normal":
            root.state("normal")
            root.update_idletasks()
        self.geometria = root.geometry()
        self.ancho, self.alto = px(585), px(198)
        root.minsize(self.ancho, self.alto)
        root.title("Vision Bot   ·   Sesión en curso")
        root.attributes("-topmost", True)
        root.geometry(f"{self.ancho}x{self.alto}+14+14")
        cuerpo = bloque(pagina, PANEL, borde=True)
        cuerpo.pack(fill="both", expand=True, padx=px(8), pady=px(8))
        pie = bloque(cuerpo)
        pie.pack(side="bottom", fill="x", padx=px(14), pady=(0, px(9)))
        boton(pie, "Detener  ·  F10", panel.cancelar, tam=13, padx=11, pady=5).pack(side="right")
        self.posicion = etiqueta(pie, "", 13, SUAVE, anchor="w")
        self.posicion.pack(side="left", fill="x", expand=True)
        self.img = tk.Canvas(cuerpo, width=px(195), height=px(100), bg=FONDO, highlightthickness=0)
        self.img.pack(side="right", padx=px(14))
        txt = bloque(cuerpo)
        txt.pack(expand=True, fill="both", padx=(px(16), 0), pady=px(12))
        self.titulo = etiqueta(txt, "Preparando…", 16, MENTA, True, anchor="w")
        self.titulo.pack(fill="x")
        self.info = etiqueta(txt, "", 14, LETRA, wraplength=px(326), justify="left", anchor="w")
        self.info.pack(fill="both", expand=True)
        root.update_idletasks()

    def mostrar(self, titulo, mensaje, detalle):
        if detalle is not None and len(detalle) == 3:
            x, y = detalle[2]
            self.posicion.config(text=f"Punto en pantalla   X {x}    Y {y}")
            win.apartar(self.root, x, y)
            detalle = detalle[:2]
        else:
            self.posicion.config(text="F9 guarda la grabación" if "Grabando" in titulo
                                 else "Activa la ventana de destino para usar F8")
        if len(titulo) > 36:
            mensaje = mensaje + "  " + titulo[:70]
            titulo = "Revisa la propuesta"
        self.titulo.config(text=titulo)
        self.info.config(text=mensaje)
        if detalle is not None:
            objetivo(self.img, detalle, 2)
        else:
            self.img.delete("all")
            self.img.create_text(px(97), px(50), text="VISION  /  BOT", fill=MENTA, font=fuente(14, True))

    def restaurar(self):
        root = self.root
        root.attributes("-topmost", self.encima)
        root.title(self.titulo_anterior)
        root.minsize(*self.minimo)
        root.geometry(self.geometria)
        if self.anterior == "zoomed":
            root.state("zoomed")


class Panel(Navegacion):
    def __init__(self, root, instancia=None):
        self.root = root
        self.instancia = instancia
        self.cerrando = False
        sx, sy = root.winfo_screenwidth(), root.winfo_screenheight()
        estilo.FACTOR = min(max(1, win.u.GetDpiForSystem()/96), sx/1120, (sy-90)/700)
        root.title("Vision Bot   ·   Automatización visual")
        root.configure(bg=FONDO)
        ancho, alto = px(1040), px(690)
        root.geometry(f"{ancho}x{alto}+{(sx-ancho)//2}+{max(0,(sy-alto)//2-24)}")
        root.minsize(ancho, alto)
        root.protocol("WM_DELETE_WINDOW", self.cerrar)
        self.eventos = Queue()
        self.sesion = self.aviso = self.demo = None
        self.ruc = tk.StringVar()
        self.auto = tk.BooleanVar()
        self.desde = tk.BooleanVar()
        self.servidor = None
        self.conectando = False
        self.limite = tk.IntVar(value=1)
        self.consentir = tk.BooleanVar()
        self.aprender_ia = tk.BooleanVar()
        self.retorno_captura = None
        self.estilos()
        self.rutinas = [consulta()]
        errores = 0
        if rutinas.DATOS.is_dir() and rutinas.DATOS.resolve() == rutinas.DATOS:
            for ruta in sorted(rutinas.DATOS.glob("*.json"), key=lambda p: p.name):
                try:
                    self.rutinas.append(cargar(ruta))
                except (ValueError, OSError, KeyError, TypeError, AttributeError, cv.error, RecursionError):
                    errores += 1
        self.preparar_vistas()
        self.cabecera()
        self.pie()
        self.cuerpo = bloque(self.principal, FONDO)
        self.cuerpo.pack(fill="both", expand=True, padx=px(29), pady=(px(19), px(21)))
        self.rutinas_ui()
        self.ia_ui()
        self.tab(0)
        self.elegir(0)
        if errores:
            self.estado(f"No se pudieron cargar {errores} rutinas. Se conservaron los archivos.", ORO)
        threading.Thread(target=self.detectar, daemon=True).start()
        root.after(45, self.actualizar)

    def estilos(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TCombobox", foreground=LETRA, fieldbackground=ALTO, background=ALTO,
                        padding=px(7), bordercolor=LINEA, lightcolor=ALTO, darkcolor=ALTO,
                        arrowcolor=MENTA, arrowsize=px(14))
        style.map("TCombobox", fieldbackground=[("readonly", ALTO)], foreground=[("readonly", LETRA)],
                  selectforeground=[("readonly", LETRA)], selectbackground=[("readonly", ALTO)])
        style.configure("Vertical.TScrollbar", background=LINEA, troughcolor=PANEL, borderwidth=0,
                        lightcolor=LINEA, darkcolor=LINEA, arrowcolor=SUAVE, arrowsize=px(11))
        for k, v in (("background", ALTO), ("foreground", LETRA), ("selectBackground", SELEC),
                     ("selectForeground", MENTA), ("font", fuente(14))):
            self.root.option_add("*TCombobox*Listbox." + k, v)

    def cabecera(self):
        cab = bloque(self.principal, FONDO)
        cab.pack(fill="x", padx=px(29), pady=(px(22), px(19)))
        insignia(cab).pack(side="left")
        etiqueta(cab, "Vision", 25, LETRA, True).pack(side="left", padx=(px(12), 0))
        etiqueta(cab, " Bot", 25, MENTA, True).pack(side="left")
        self.tabs = []
        for i, t in enumerate(("Rutinas", "Asistente IA")):
            b = etiqueta(cab, t, 15, SUAVE, True, cursor="hand2")
            b.pack(side="left", padx=(px(42 if i == 0 else 28), 0))
            b.bind("<Button-1>", lambda _, n=i: self.tab(n))
            self.tabs.append(b)
        self.gpu = etiqueta(cab, "Comprobando OpenCL…", 13, SUAVE)
        self.gpu.pack(side="right")
        bloque(self.principal, LINEA, height=1).pack(fill="x")

    def pie(self):
        pie = bloque(self.principal)
        pie.pack(side="bottom", fill="x")
        etiqueta(pie, "F10   Detener", 13, ROJO, True).pack(side="right", padx=px(25))
        etiqueta(pie, "F8   Confirmar      F9   Guardar grabación", 13, SUAVE).pack(side="right")
        self.estado_ui = etiqueta(pie, "●   Listo  ·  Control manual", 13, MENTA, anchor="w")
        self.estado_ui.pack(fill="x", padx=px(29), pady=px(11))

    def detectar(self):
        self.eventos.put(("gpu", vision.iniciar_opencl()))

    def estado(self, texto, color=MENTA):
        self.estado_ui.config(text=texto, fg=color)

    def tab(self, n):
        for i, cont in enumerate((self.vista, self.ia)):
            cont.pack_forget()
            self.tabs[i].config(fg=MENTA if i == n else SUAVE)
        (self.vista, self.ia)[n].pack(fill="both", expand=True)
        if n == 1 and not self.servidor:
            self.conectar()

    def rutinas_ui(self):
        self.vista = bloque(self.cuerpo, FONDO)
        bar = bloque(self.vista, FONDO)
        bar.pack(fill="x", pady=(0, px(18)))
        self.lista = ttk.Combobox(bar, state="readonly", font=fuente(17, True), width=23)
        self.lista.bind("<<ComboboxSelected>>", lambda _: self.elegir(self.lista.current()))
        self.lista.pack(side="left")
        boton(bar, "+ Nueva", lambda: CrearRutina(self), tam=14, padx=12).pack(side="left", padx=px(8))
        boton(bar, "Rutina", self.gestionar_rutina, tam=14, padx=12).pack(side="left")
        boton(bar, "{ }  JSON", self.editar_json, tam=14, padx=12).pack(side="left", padx=px(8))
        boton(bar, "●   Grabar clics", lambda: self.iniciar("grabar")).pack(side="right")
        boton(bar, "Probar en práctica", self.practicar).pack(side="right", padx=px(10))
        izq = bloque(self.vista, borde=True)
        izq.pack(side="left", fill="both", expand=True, padx=(0, px(17)))
        cab = bloque(izq)
        cab.pack(fill="x", padx=px(14), pady=px(8))
        etiqueta(cab, "Secuencia", 17, LETRA, True).pack(side="left")
        self.cuenta = etiqueta(cab, "", 13, SUAVE)
        self.cuenta.pack(side="left", padx=px(12))
        boton(cab, "+ Paso", lambda: EditorPaso(self, True), True, 13, 12, 5).pack(side="right")
        boton(cab, "Por nombres", lambda: CrearRutina(self, True), tam=13, padx=11, pady=5).pack(side="right", padx=px(8))
        acciones = bloque(izq)
        acciones.pack(side="bottom", fill="x", padx=px(11), pady=px(8))
        self.acciones = []
        for nombre, fn in [("Editar paso", self.editar_paso), ("↑", lambda: self.mover(-1)),
                           ("↓", lambda: self.mover(1)), ("Duplicar", self.duplicar), ("Quitar", self.quitar)]:
            b = boton(acciones, nombre, fn, tam=14, padx=12, pady=6)
            b.pack(side="left", padx=px(3))
            self.acciones.append(b)
        bloque(izq, LINEA, height=1).pack(side="bottom", fill="x")
        bloque(izq, LINEA, height=1).pack(fill="x")
        cont = bloque(izq)
        cont.pack(fill="both", expand=True)
        self.scroll = ttk.Scrollbar(cont, orient="vertical")
        self.canvas = tk.Canvas(cont, width=px(430), height=10, bg=PANEL, highlightthickness=0,
                                yscrollcommand=self.scroll.set)
        self.scroll.configure(command=self.canvas.yview)
        self.scroll.pack(side="right", fill="y")
        self.canvas.pack(fill="both", expand=True)
        self.filas = bloque(self.canvas)
        self.vent = self.canvas.create_window(0, 0, anchor="nw", window=self.filas)
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.vent, width=e.width))
        self.filas.bind("<Configure>", lambda _: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.root.bind("<MouseWheel>", self.rueda)
        der = bloque(self.vista, FONDO, width=px(435))
        der.pack(side="right", fill="y")
        der.pack_propagate(False)
        p = bloque(der, borde=True)
        p.pack(fill="x")
        top = bloque(p)
        top.pack(fill="x", padx=px(20), pady=px(13))
        etiqueta(top, "Objetivo visual", 16, LETRA, True).pack(side="left")
        self.numero = etiqueta(top, "", 13, MENTA, True)
        self.numero.pack(side="right")
        self.preview = tk.Canvas(p, width=px(393), height=px(110), bg=FONDO, highlightthickness=0)
        self.preview.pack()
        self.preview.bind("<Button-1>", self.punto_preview)
        self.descripcion = etiqueta(p, "", 13, SUAVE, wraplength=px(390), anchor="w", justify="left", height=2)
        self.descripcion.pack(fill="x", padx=px(20), pady=px(9))
        op = bloque(der, borde=True)
        op.pack(fill="both", expand=True, pady=(px(14), 0))
        dentro = bloque(op)
        dentro.pack(fill="both", expand=True, padx=px(20), pady=px(15))
        self.iniciar_ui = boton(dentro, "▶    Iniciar rutina", self.lanzar, True, 16, pady=10)
        self.iniciar_ui.pack(side="bottom", fill="x")
        self.dato = bloque(dentro)
        etiqueta(self.dato, "RUC de la empresa", 14, LETRA, True).pack(side="left")
        campo(self.dato, self.ruc, width=17).pack(side="right")
        self.desde_ui = check(dentro, "Empezar en el paso seleccionado", self.desde)
        self.desde_ui.pack(fill="x", pady=(px(8), px(6)))
        check(dentro, "Clics automáticos entre pausas", self.auto).pack(fill="x")
        etiqueta(dentro, "Si lo dejas desactivado, F8 confirma cada clic.", 13, SUAVE).pack(anchor="w", pady=px(6))

    def rueda(self, e):
        if self.vista.winfo_ismapped() and self.filas.winfo_height() > self.canvas.winfo_height():
            self.canvas.yview_scroll(-int(e.delta/120), "units")

    def elegir(self, idx):
        self.lista.configure(values=[r.nombre for r in self.rutinas])
        self.lista.current(idx)
        self.rutina = self.rutinas[idx]
        self.auto.set(False)
        self.desde.set(False)
        self.dato.pack_forget()
        if any(p.tipo == "ruc" for p in self.rutina.pasos):
            self.dato.pack(before=self.desde_ui, fill="x", pady=(0, px(4)))
        total = len(self.rutina.pasos)
        self.cuenta.config(text=f"{total} paso" if total == 1 else f"{total} pasos")
        self.rows = []
        for child in self.filas.winfo_children():
            child.destroy()
        for i, paso in enumerate(self.rutina.pasos):
            fila = bloque(self.filas, height=px(34), cursor="hand2")
            fila.pack(fill="x")
            fila.pack_propagate(False)
            bloque(fila, PANEL, width=px(3)).pack(side="left", fill="y")
            etiqueta(fila, f"{i+1:02}", 13, SUAVE, True).pack(side="left", padx=px(16))
            tipo = TIPOS[paso.tipo]
            color = ORO if paso.tipo in ("pausa", "aprender", "punto") else AZUL if paso.tipo == "ruc" else SUAVE
            etiqueta(fila, tipo, 13, color).pack(side="right", padx=px(14))
            nombre = paso.nombre if len(paso.nombre) <= 39 else paso.nombre[:36].rstrip() + "…"
            etiqueta(fila, nombre, 14, LETRA, True, anchor="w").pack(side="left", fill="x", expand=True)
            for w in [fila, *fila.winfo_children()]:
                w.bind("<Button-1>", lambda _, j=i: self.seleccionar(j))
                w.bind("<Double-Button-1>", lambda _: self.editar_paso())
            self.rows.append(fila)
        self.canvas.yview_moveto(0)
        self.iniciar_ui.config(state="normal" if total else "disabled")
        self.desde_ui.config(state="normal" if total else "disabled")
        if total:
            self.seleccionar(0)
        else:
            self.indice = -1
            for b in self.acciones:
                b.config(state="disabled")
            self.desde_ui.config(text="Empezar en el paso seleccionado")
            etiqueta(self.filas, "Añade el primer botón", 18, LETRA, True).pack(pady=(px(78), px(9)))
            etiqueta(self.filas, "Usa + Paso para capturarlo o escribe una lista.", 14, SUAVE).pack()
            boton(self.filas, "Añadir por nombres", lambda: CrearRutina(self, True)).pack(pady=px(15))
            self.numero.config(text="SIN PASOS")
            self.preview.config(cursor="arrow")
            objetivo(self.preview, None, vacio="Sin objetivo")
            self.descripcion.config(text="Aquí verás la imagen y el punto de clic de cada botón.")

    def seleccionar(self, i):
        self.indice = i
        for n, b in enumerate(self.acciones):
            limite = (n == 1 and not i) or (n == 2 and i == len(self.rows)-1)
            b.config(state="disabled" if limite else "normal")
        for j, fila in enumerate(self.rows):
            color = SELEC if i == j else PANEL
            fila.config(bg=color)
            for k, w in enumerate(fila.winfo_children()):
                w.config(bg=MENTA if k == 0 and i == j else color)
        paso = self.rutina.pasos[i]
        self.numero.config(text=f"PASO  {i+1:02}")
        detalle = (paso.imagen, paso.punto) if paso.imagen is not None else None
        self.preview.config(cursor="crosshair" if detalle else "hand2")
        titulo = {"pausa":"Ⅱ   Intervención manual", "aprender":"Enseñar con F8", "espera":"Espera sin clic",
                  "punto":"Punto fijo en la ventana"}.get(paso.tipo, "")
        objetivo(self.preview, detalle, vacio=titulo)
        demora = "1–2,5 s al azar" if paso.espera_aleatoria else f"{paso.espera:g} s fijos"
        texto = f"X {paso.punto[0]}   Y {paso.punto[1]}   ·   {demora}   ·   Clic en la imagen para ajustar."
        if paso.tipo == "pausa":
            texto = paso.nombre
        if paso.tipo == "punto":
            texto = f"Ventana  X {paso.posicion[0]}   Y {paso.posicion[1]}   ·   {demora}   ·   Requiere F8."
        if paso.tipo == "espera":
            texto = f"Espera {paso.espera:g} segundos antes de continuar."
        if paso.tipo == "aprender":
            texto = "Apunta al botón durante la primera ejecución y pulsa F8. Se guardará al confirmar."
        if paso.tipo == "radio":
            texto = "Si R.U.C. ya está seleccionado, se omite este clic."
        if paso.tipo == "ruc":
            texto = f"{ESCRITURAS[paso.escritura]}   ·   {demora}\nF8 confirma el RUC. No se guarda en la rutina."
        if paso.tipo == "texto":
            texto = f"{ESCRITURAS[paso.escritura]}   ·   {demora}\nF8 confirma la escritura de «{paso.texto[:33]}»."
        if paso.tipo == "guardar":
            texto = "Revisa el destino. F8 abre el diálogo para que elijas dónde guardar."
        self.descripcion.config(text=texto)
        self.desde_ui.config(text=f"Empezar en el paso {i+1:02} seleccionado")

    def mostrar_fila(self, idx):
        if self.rows:
            idx = min(max(0, idx), len(self.rows)-1)
            self.seleccionar(idx)
            self.filas.update_idletasks()
            if self.filas.winfo_height() > self.canvas.winfo_height():
                self.canvas.yview_moveto(max(0, idx-4) / len(self.rows))

    def punto_preview(self, e):
        if self.rows:
            EditorPaso(self, punto=estilo.punto_canvas(self.preview, e.x, e.y))

    def editar_paso(self):
        if self.rows:
            EditorPaso(self)

    def editar_json(self):
        try:
            EditorJSON(self)
        except (OSError, ValueError, cv.error) as e:
            self.informar("No se pudo abrir el JSON", str(e)[:320])

    def nombre_unico(self, nombre):
        ocupados = {clave(r.nombre) for r in self.rutinas}
        n, base = 2, nombre[:70]
        while clave(nombre) in ocupados:
            nombre = f"{base} ({n})"
            n += 1
        return nombre

    def borrador(self):
        if self.rutina.archivo:
            return self.rutina.copia()
        return self.rutina.copia(self.nombre_unico(self.rutina.nombre + " · copia"))

    def registrar(self, r, idx):
        for n, anterior in enumerate(self.rutinas):
            if anterior.archivo == r.archivo and r.archivo:
                self.rutinas[n] = r
                break
        else:
            self.rutinas.append(r)
            n = len(self.rutinas)-1
        self.elegir(n)
        self.mostrar_fila(idx)

    def persistir(self, r, idx):
        if any(clave(p.nombre) == clave(r.nombre) and (not r.archivo or p.archivo != r.archivo)
               for p in self.rutinas):
            raise ValueError("Ya existe ese nombre. Usa otro para distinguir las rutinas.")
        copia = self.rutina.archivo is None and r.archivo is None and r.nombre.startswith(self.rutina.nombre)
        r.guardar()
        self.registrar(r, idx)
        self.estado("Guardado en datos · Se conserva el ejemplo original." if copia else "Cambios guardados en datos.")

    def guardar_cambio(self, r, idx):
        try:
            self.persistir(r, idx)
        except (ValueError, OSError, cv.error) as e:
            self.informar("No se guardó el cambio", str(e)[:320])

    def renombrar(self, duplicar):
        r = self.rutina.copia(self.nombre_unico(self.rutina.nombre+" · copia")) if duplicar else self.borrador()
        def guardar(nombre):
            r.nombre = nombre
            self.guardar_cambio(r, self.indice)

        self.informar("Guardar una copia" if duplicar else "Renombrar rutina",
                      "Elige un nombre para la rutina.", guardar, "Guardar", inicial=r.nombre)

    def mover(self, direccion):
        idx = self.indice + direccion
        if 0 <= idx < len(self.rows):
            r = self.borrador()
            r.pasos.insert(idx, r.pasos.pop(self.indice))
            self.guardar_cambio(r, idx)

    def duplicar(self):
        r = self.borrador()
        idx = self.indice + 1
        r.pasos.insert(idx, replace(r.pasos[self.indice]))
        self.guardar_cambio(r, idx)

    def quitar(self):
        def confirmar():
            r = self.borrador()
            r.pasos.pop(self.indice)
            self.guardar_cambio(r, self.indice)

        self.informar("Quitar paso", f"¿Quitar el paso {self.indice+1} de la secuencia?", confirmar, "Quitar")

    def recargar(self):
        try:
            self.registrar(cargar(self.rutina.archivo), self.indice)
            self.estado("JSON recargado.")
        except (ValueError, OSError, TypeError, cv.error, RecursionError) as e:
            self.informar("JSON inválido", str(e)[:320])

    def archivar(self):
        def confirmar():
            try:
                self.rutina.archivar()
            except (ValueError, OSError) as e:
                return self.informar("No se archivó", str(e)[:320])
            self.rutinas.pop(self.lista.current())
            self.elegir(0)
            self.estado("Rutina archivada. Los recortes compartidos se conservan.")

        self.informar("Archivar rutina", "¿Mover esta rutina a datos/papelera?", confirmar, "Archivar")

    def ia_ui(self):
        self.ia = bloque(self.cuerpo, FONDO)
        bar = bloque(self.ia, FONDO)
        bar.pack(fill="x", pady=(0, px(20)))
        etiqueta(bar, "Asistente visual", 23, LETRA, True).pack(side="left")
        boton(bar, "Comprobar conexión", self.conectar).pack(side="right")
        panel = bloque(self.ia, borde=True)
        panel.pack(side="left", fill="both", expand=True, padx=(0, px(18)))
        a = bloque(panel)
        a.pack(fill="both", expand=True, padx=px(25), pady=px(22))
        etiqueta(a, "¿Qué quieres hacer en la ventana?", 18, LETRA, True).pack(anchor="w")
        etiqueta(a, "Ejemplo   ·   Haz clic en el botón Consultar.", 14, SUAVE).pack(anchor="w", pady=px(8))
        self.meta = tk.Text(a, width=36, height=4, bg=FONDO, fg=LETRA, padx=px(14), pady=px(12),
                            wrap="word", insertbackground=MENTA, font=fuente(16), relief="flat",
                            highlightthickness=1, highlightbackground=LINEA, highlightcolor=MENTA)
        self.meta.pack(fill="both", expand=True, pady=(0, px(16)))
        controles = bloque(a)
        controles.pack(fill="x")
        etiqueta(controles, "Máximo de propuestas", 14, LETRA, True).pack(side="left")
        ttk.Combobox(controles, state="readonly", textvariable=self.limite, values=(1, 3, 5, 8),
                     font=fuente(14), width=4).pack(side="right")
        check(a, "Aprender de mis confirmaciones y guardar los recortes", self.aprender_ia).pack(fill="x", pady=(px(10), px(4)))
        check(a, "Autorizo enviar la ventana elegida a mi Colab", self.consentir).pack(fill="x", pady=(0, px(10)))
        boton(a, "Elegir ventana y pedir propuesta", self.pedir, True, 15, pady=11).pack(fill="x")
        der = bloque(self.ia, borde=True, width=px(379))
        der.pack(side="right", fill="y")
        der.pack_propagate(False)
        b = bloque(der)
        b.pack(fill="both", expand=True, padx=px(23), pady=px(22))
        etiqueta(b, "Conexión a Colab", 18, LETRA, True).pack(anchor="w")
        self.conexion_ui = etiqueta(b, "Sin comprobar", 15, SUAVE, True)
        self.conexion_ui.pack(anchor="w", pady=(px(14), px(5)))
        self.info_ia = etiqueta(b, "Comprueba el túnel antes de iniciar.", 14, SUAVE, wraplength=px(320), justify="left")
        self.info_ia.pack(anchor="w")
        bloque(b, LINEA, height=1).pack(fill="x", pady=px(20))
        for titulo, nota in [
            ("01   Vincula una ventana", "Actívala y pulsa F8. Evita ventanas con contraseñas o información privada."),
            ("02   Revisa cada propuesta", "F8 autoriza un clic en el punto marcado. F10 cancela y te devuelve el control."),
            ("03   Memoria local", "Repite el objetivo aprendido para usarlo sin enviar imágenes. F7 corrige el punto antes de confirmar.")]:
            etiqueta(b, titulo, 14, LETRA, True).pack(anchor="w")
            etiqueta(b, nota, 13, SUAVE, wraplength=px(315), justify="left").pack(anchor="w", pady=(px(3), px(13)))

    def conectar(self):
        if self.conectando:
            return
        self.conectando = True
        self.servidor = None
        self.conexion_ui.config(text="Comprobando…", fg=SUAVE)
        self.info_ia.config(text="Solo se consultan los datos del servidor.")
        def comprobar():
            try:
                res = asistente.estado()
            except Exception as e:
                res = str(e)
            self.eventos.put(("conexion", res))
        threading.Thread(target=comprobar, daemon=True).start()

    def pedir(self):
        meta = self.meta.get("1.0", "end").strip()
        if not 1 <= len(meta) <= 1200:
            return self.estado("Escribe un objetivo de hasta 1200 caracteres.", ORO)
        try:
            conocida = recordar(meta, self.rutinas)
        except ValueError as exc:
            return self.estado(str(exc), ORO)
        if conocida is not None:
            self.consentir.set(False)
            if any(p.tipo != "clic" for p in conocida.pasos):
                return self.estado("La rutina cambió de acciones. Iníciala desde Rutinas.", ORO)
            self.iniciar("memoria", rutina=conocida, aprender=self.aprender_ia.get(), hasta=self.limite.get())
            return
        if not self.servidor or not self.servidor.vision:
            self.conectar()
            return self.estado("Comprueba que el modelo tenga visión y vuelve a iniciar.", ORO)
        if not self.consentir.get():
            return self.estado("Autoriza el envío a Colab para usar el asistente.", ORO)
        self.consentir.set(False)
        self.iniciar("ia", meta=meta, modelo=self.servidor.modelo, limite=self.limite.get(),
                     aprender=self.aprender_ia.get())

    def lanzar(self):
        desde = self.indice if self.desde.get() else 0
        dato = self.ruc.get().strip()
        if any(p.tipo == "ruc" for p in self.rutina.pasos[desde:]):
            if not (dato.isascii() and dato.isdigit() and len(dato) == 13):
                return self.estado("Introduce los 13 dígitos del RUC para iniciar.", ORO)
        self.iniciar("rutina", rutina=self.rutina, automatico=self.auto.get(), ruc=dato, desde=desde,
                     aprender=True)

    def practicar(self):
        if self.sesion:
            return
        self.demo = self.abrir_vista()
        area = bloque(self.demo, FONDO)
        area.pack(expand=True, fill="both", padx=px(46), pady=px(32))
        cab = bloque(area, FONDO)
        cab.pack(fill="x")
        insignia(cab).pack(side="left")
        etiqueta(cab, "Zona de práctica", 24, LETRA, True).pack(side="left", padx=px(14))
        boton(cab, "Detener  ·  F10", self.cancelar, tam=14).pack(side="right")
        etiqueta(area, "Solo se pulsa el botón del tablero. La práctica no consulta el portal ni envía datos.",
                 15, SUAVE).pack(anchor="w", pady=(px(18), px(22)))
        panel = bloque(area, borde=True)
        panel.pack(fill="both", expand=True)
        self.guia = etiqueta(panel, "", 16, MENTA, True)
        self.guia.pack(pady=(px(18), px(12)))
        self.pizarra = tk.Canvas(panel, width=px(628), height=px(260), bg="#ffffff", highlightthickness=0)
        self.pizarra.pack(expand=True)
        self.indicacion = etiqueta(panel, "Pulsa F8 para empezar.", 15, LETRA, wraplength=px(770), height=3)
        self.indicacion.pack(fill="x", pady=(px(12), px(20)))
        self.prueba = practica()
        self.escena(0)
        self.root.update_idletasks()
        self.iniciar("demo", practica=win.raiz(self.root.winfo_id()), rutina=self.prueba,
                     automatico=self.auto.get())

    def escena(self, idx):
        self.pizarra.delete("all")
        if idx == len(self.prueba.pasos):
            self.pizarra.create_text(px(314), px(130), text="Práctica completada", fill=TINTA, font=fuente(23, True))
            self.guia.config(text="Se recibieron los tres clics.")
            return
        paso = self.prueba.pasos[idx]
        self.guia.config(text=f"PASO  {idx+1} DE 3     ·     {paso.nombre}")
        x, y = [(129, 64), (460, 130), (250, 194)][idx]
        self.pizarra.foto = foto(paso.imagen)
        obj = self.pizarra.create_image(px(x), px(y), image=self.pizarra.foto)
        self.pizarra.tag_bind(obj, "<Button-1>", lambda _: self.escena(idx+1))

    def aviso_practica(self, titulo, mensaje, detalle):
        self.indicacion.config(text=mensaje)
        # Marcar por fuera del recorte para que la comprobación visual siga siendo válida.
        self.pizarra.delete("marca")
        if detalle is not None and len(detalle) == 3:
            x, y = detalle[2]
            x -= self.pizarra.winfo_rootx()
            y -= self.pizarra.winfo_rooty()
            self.pizarra.create_line(x, y-48, x, y-28, fill=TINTA, width=3,
                                     arrow="last", tags="marca")

    def iniciar(self, modo, **opciones):
        if self.sesion:
            return
        if modo == "grabar":
            return self.informar(
                "Grabar una rutina",
                "Activa la ventana y pulsa F8. Espera a ver «Grabando» antes de hacer clic. "
                "F9 guarda y F10 descarta.\n\nLos recortes se guardan en datos. Evita campos privados.",
                lambda: self._iniciar(modo, opciones), "Continuar")
        self._iniciar(modo, opciones)

    def _iniciar(self, modo, opciones):
        if self.sesion:
            return
        if modo != "demo":
            self.aviso = VistaCompacta(self, self.abrir_vista())
        sesion = Sesion(lambda t, m, d=None: self.eventos.put(("aviso", (t, m, d))))
        self.sesion = sesion

        def correr():
            try:
                res = sesion.iniciar(modo, **opciones)
            except Detenido:
                res = "Sesión detenida. Tienes el control."
            except Exception as exc:
                res = exc
            self.eventos.put(("final", (modo, res)))
        threading.Thread(target=correr, daemon=True).start()

    def terminar(self, modo, res):
        indice = self.sesion.indice
        aprendida = self.sesion.aprendida
        self.sesion = None
        if self.aviso:
            self.aviso.restaurar()
        self.aviso = None
        self.demo = None
        self.volver()
        self.al_frente()
        if modo == "capturar":
            retorno = self.retorno_captura
            self.retorno_captura = None
            retorno(res if isinstance(res, Paso) else None)
            if isinstance(res, Exception):
                self.informar("Capturar botón", str(res)[:320])
            return
        if aprendida:
            self.registrar(aprendida, indice if indice is not None else len(aprendida.pasos)-1)
        if isinstance(res, Rutina):
            self.rutinas.append(res)
            self.elegir(len(self.rutinas)-1)
            self.estado("Grabación guardada. Revisa los recortes antes de reproducir.")
        elif isinstance(res, Exception):
            if modo == "rutina" and indice is not None:
                self.mostrar_fila(indice)
                self.desde.set(True)
            if modo == "ia":
                self.conectar()
            self.estado("Se detuvo la sesión. Revisa el último paso.", ORO)
            self.informar("Sesión detenida", str(res)[:320])
        else:
            self.estado("Aprendido y guardado en Rutinas." if aprendida else str(res))
            if modo == "ia" and len(str(res)) > 60:
                self.informar("Asistente visual", str(res)[:320])

    def al_frente(self):
        if self.root.state() == "iconic":
            self.root.deiconify()
        if self.sesion and self.aviso:
            # Al reabrir durante una rutina, preservar el foco de la ventana vinculada.
            return
        self.root.lift()
        if self.root.focus_get() is None:
            self.root.focus_force()

    def actualizar(self):
        if self.instancia and self.instancia.activar() and not self.cerrando:
            self.al_frente()
        try:
            while True:
                evento, valor = self.eventos.get_nowait()
                if evento == "gpu":
                    self.gpu.config(text="●   OpenCL   ·   " + valor if valor else "●   OpenCV   ·   CPU",
                                    fg=MENTA if valor else SUAVE)
                if evento == "aviso" and self.aviso:
                    self.aviso.mostrar(*valor)
                if evento == "aviso" and self.demo:
                    self.aviso_practica(*valor)
                if evento == "final":
                    if self.cerrando:
                        self.root.destroy()
                        return
                    self.terminar(*valor)
                if evento == "conexion":
                    self.conectando = False
                    if isinstance(valor, asistente.Servidor):
                        self.servidor = valor
                        self.conexion_ui.config(text="●   Visión disponible" if valor.vision else "Sin visión",
                                                fg=MENTA if valor.vision else ORO)
                        self.info_ia.config(text=f"{valor.modelo}\n{asistente.BASE_URL}\nContexto de {valor.contexto:,} tokens")
                    else:
                        self.conexion_ui.config(text="Sin conexión", fg=ORO)
                        self.info_ia.config(text=valor[:145])
        except Empty:
            pass
        self.root.after(45, self.actualizar)

    def cancelar(self):
        if self.sesion:
            self.sesion.teclas.fin.set()

    def cerrar(self):
        if not self.sesion:
            self.root.destroy()
        elif not self.cerrando:
            self.cerrando = True
            self.cancelar()
            # Dar margen para soltar los atajos y restaurar el portapapeles.
            self.root.after(1500, self.root.destroy)
