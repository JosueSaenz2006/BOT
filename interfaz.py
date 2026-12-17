"""Panel nativo de Windows. Tk vive en el hilo principal y las sesiones en otro hilo."""
from queue import Queue, Empty
import threading
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

import cv2 as cv
from dataclasses import replace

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


class Aviso:
    def __init__(self, root):
        self.win = tk.Toplevel(root, bg=PANEL)
        self.win.overrideredirect(True)
        self.win.geometry(f"{px(524)}x{px(122)}+14+14")
        self.win.attributes("-topmost", True)
        bloque(self.win, MENTA, width=px(4)).pack(side="left", fill="y")
        self.img = tk.Canvas(self.win, width=px(185), height=px(94), bg=FONDO, highlightthickness=0)
        self.img.pack(side="right", padx=px(10))
        txt = bloque(self.win)
        txt.pack(expand=True, fill="both", padx=(px(14), 0), pady=px(9))
        self.titulo = etiqueta(txt, "Preparando…", 15, MENTA, True, anchor="w")
        self.titulo.pack(fill="x")
        self.pie = etiqueta(txt, "F10    Detener", 12, ROJO, True, anchor="w")
        self.pie.pack(fill="x", side="bottom")
        self.info = etiqueta(txt, "", 13, LETRA, wraplength=px(292), justify="left", anchor="w")
        self.info.pack(fill="both", expand=True)
        self.win.update_idletasks()
        win.flotante(self.win, 14, 14)
        self.marca = tk.Toplevel(self.win)
        self.marca.overrideredirect(True)
        self.marca.geometry("52x52+0+0")
        self.marca.attributes("-transparentcolor", "#010101")
        diana = tk.Canvas(self.marca, bg="#010101", highlightthickness=0)
        diana.pack(fill="both", expand=True)
        for color, grosor in ((FONDO, 6), (MENTA, 3)):
            diana.create_oval(8, 8, 44, 44, outline=color, width=grosor)
        self.marca.update_idletasks()
        win.flotante(self.marca, -32000, -32000)
        self.win.after(100, self.mover)

    def mover(self):
        # Apartar el aviso cuando el usuario quiere interactuar debajo de él.
        if not self.win.winfo_exists():
            return
        x, y = win.cursor()
        a, b = self.win.winfo_rootx(), self.win.winfo_rooty()
        if a-8 <= x <= a+px(524)+8 and b-8 <= y <= b+px(122)+8:
            win.flotante(self.win, 14, self.win.winfo_screenheight()-px(200) if b < 40 else 14)
        self.win.after(100, self.mover)

    def mostrar(self, titulo, mensaje, detalle):
        if detalle is not None and len(detalle) == 3:
            x, y = detalle[2]
            a, b = self.win.winfo_rootx(), self.win.winfo_rooty()
            if a-30 <= x <= a+px(524)+30 and b-30 <= y <= b+px(122)+30:
                win.flotante(self.win, 14, self.win.winfo_screenheight()-px(200) if b < 40 else 14)
            win.flotante(self.marca, x-26, y-26)
            detalle = detalle[:2]
        else:
            win.flotante(self.marca, -32000, -32000)
        if len(titulo) > 34:
            mensaje = mensaje + "  " + titulo[:78]
            titulo = "Revisa la propuesta"
        self.titulo.config(text=titulo)
        self.info.config(text=mensaje)
        if detalle is not None:
            objetivo(self.img, detalle, 2)
        else:
            self.img.delete("all")
            self.img.create_text(px(92), px(47), text="VISION  /  BOT", fill=MENTA, font=fuente(14, True))


class Panel:
    def __init__(self, root):
        self.root = root
        sx, sy = root.winfo_screenwidth(), root.winfo_screenheight()
        estilo.FACTOR = min(max(1, win.u.GetDpiForSystem()/96), sx/1120, (sy-90)/700)
        root.title("Vision Bot   ·   Rutinas y tiempos")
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
        self.cabecera()
        self.pie()
        self.cuerpo = bloque(root, FONDO)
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
        cab = bloque(self.root, FONDO)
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
        bloque(self.root, LINEA, height=1).pack(fill="x")

    def pie(self):
        pie = bloque(self.root)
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
        boton(bar, "Rutina ▾", self.editar, tam=14, padx=12).pack(side="left")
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
            messagebox.showerror("No se pudo abrir el JSON", str(e), parent=self.root)

    def editar(self):
        menu = tk.Menu(self.root, tearoff=False, font=fuente(14))
        menu.add_command(label="Renombrar…", command=lambda: self.renombrar(False))
        menu.add_command(label="Guardar una copia…", command=lambda: self.renombrar(True))
        menu.add_command(label="Editar JSON…", command=self.editar_json)
        if self.rutina.archivo:
            menu.add_command(label="Recargar desde JSON", command=self.recargar)
            menu.add_separator()
            menu.add_command(label="Archivar rutina…", command=self.archivar)
        menu.tk_popup(*self.root.winfo_pointerxy())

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
            messagebox.showwarning("No se guardó el cambio", str(e), parent=self.root)

    def renombrar(self, duplicar):
        r = self.rutina.copia(self.nombre_unico(self.rutina.nombre+" · copia")) if duplicar else self.borrador()
        nombre = simpledialog.askstring("Rutina", "Nombre de la rutina", initialvalue=r.nombre, parent=self.root)
        if nombre and nombre.strip():
            r.nombre = nombre.strip()
            self.guardar_cambio(r, self.indice)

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
        if messagebox.askyesno("Editar rutina", f"¿Quitar el paso {self.indice+1}?", parent=self.root):
            r = self.borrador()
            r.pasos.pop(self.indice)
            self.guardar_cambio(r, self.indice)

    def recargar(self):
        try:
            self.registrar(cargar(self.rutina.archivo), self.indice)
            self.estado("JSON recargado.")
        except (ValueError, OSError, TypeError, cv.error, RecursionError) as e:
            messagebox.showwarning("JSON inválido", str(e), parent=self.root)

    def archivar(self):
        if messagebox.askyesno("Archivar", "¿Mover esta rutina a datos/papelera?", parent=self.root):
            try:
                self.rutina.archivar()
            except (ValueError, OSError) as e:
                return messagebox.showwarning("No se archivó", str(e), parent=self.root)
            self.rutinas.pop(self.lista.current())
            self.elegir(0)
            self.estado("Rutina archivada. Los recortes compartidos se conservan.")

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
        self.demo = tk.Toplevel(self.root, bg=PANEL)
        self.demo.title("Vision Bot   ·   Zona de práctica")
        self.demo.geometry(f"{px(700)}x{px(430)}+{(self.root.winfo_screenwidth()-px(700))//2}+{px(178)}")
        self.demo.resizable(False, False)
        self.demo.protocol("WM_DELETE_WINDOW", self.cancelar)
        etiqueta(self.demo, "Zona de práctica", 23, MENTA, True).pack(pady=(px(24), px(8)))
        etiqueta(self.demo, "Aquí los botones solo cambian la escena. No se envían datos.", 15, SUAVE).pack()
        self.pizarra = tk.Canvas(self.demo, width=px(628), height=px(215), bg="#ffffff", highlightthickness=0)
        self.pizarra.pack(pady=px(18))
        self.guia = etiqueta(self.demo, "", 15, LETRA, True)
        self.guia.pack()
        self.prueba = practica()
        self.escena(0)
        self.demo.update_idletasks()
        self.iniciar("demo", practica=win.raiz(self.demo.winfo_id()), rutina=self.prueba, automatico=self.auto.get())
        self.demo.after(200, self.demo.lift)
        self.demo.after(320, self.demo.focus_set)

    def escena(self, idx):
        self.pizarra.delete("all")
        if idx == len(self.prueba.pasos):
            self.pizarra.create_text(px(314), px(108), text="Práctica completada", fill=TINTA, font=fuente(23, True))
            self.guia.config(text="Se recibieron los tres clics.")
            return
        paso = self.prueba.pasos[idx]
        self.guia.config(text=f"{idx+1}/3   ·   {paso.nombre}     /     F8 confirma     /     F10 detiene")
        x, y = [(129, 64), (460, 121), (250, 170)][idx]
        self.pizarra.foto = foto(paso.imagen)
        obj = self.pizarra.create_image(px(x), px(y), image=self.pizarra.foto)
        self.pizarra.tag_bind(obj, "<Button-1>", lambda _: self.escena(idx+1))

    def iniciar(self, modo, **opciones):
        if self.sesion:
            return
        if modo == "grabar" and not messagebox.askokcancel(
                "Grabar una rutina", "Activa la ventana y pulsa F8. Cuando aparezca «Grabando», haz clic en los controles. "
                "F9 guarda y F10 descarta.\n\nSe guardan recortes cerca de cada clic en la carpeta datos. "
                "Evita campos privados. No se registra lo que escribes.", parent=self.root):
            return
        self.root.withdraw()
        self.aviso = Aviso(self.root)
        self.sesion = Sesion(lambda t, m, d=None: self.eventos.put(("aviso", (t, m, d))))
        def correr():
            try:
                res = self.sesion.iniciar(modo, **opciones)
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
        self.aviso.win.destroy()
        self.aviso = None
        if self.demo:
            self.demo.destroy()
            self.demo = None
        self.root.deiconify()
        self.root.lift()
        if modo == "capturar":
            retorno = self.retorno_captura
            self.retorno_captura = None
            retorno(res if isinstance(res, Paso) else None)
            if isinstance(res, Exception):
                messagebox.showwarning("Capturar botón", str(res)[:300], parent=self.root)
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
            messagebox.showwarning("Vision Bot", str(res)[:450], parent=self.root)
        else:
            self.estado("Aprendido y guardado en Rutinas." if aprendida else str(res))
            if modo == "ia" and len(str(res)) > 60:
                messagebox.showinfo("Asistente visual", str(res), parent=self.root)

    def actualizar(self):
        try:
            while True:
                evento, valor = self.eventos.get_nowait()
                if evento == "gpu":
                    self.gpu.config(text="●   OpenCL   ·   " + valor if valor else "●   OpenCV   ·   CPU",
                                    fg=MENTA if valor else SUAVE)
                if evento == "aviso" and self.aviso:
                    self.aviso.mostrar(*valor)
                if evento == "final":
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
        self.cancelar()
        self.root.destroy()
