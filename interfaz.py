"""Panel nativo de Windows. Tk vive en el hilo principal y las sesiones en otro hilo."""
from queue import Queue, Empty
import threading
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

import cv2 as cv
from PIL import Image, ImageTk

import vision
import asistente
import windows as win
from motor import Sesion, Detenido
from rutinas import DATOS, Rutina, Paso, consulta, practica, cargar

FONDO = "#0b1019"
PANEL = "#121b28"
ALTO = "#1c293a"
LINEA = "#263448"
LETRA = "#eff5ff"
SUAVE = "#a1b1c8"
MENTA = "#54e1c5"
TINTA = "#0c2727"
AZUL = "#88baff"
ORO = "#ffc681"
ROJO = "#ff878e"
SELEC = "#19383e"
FACTOR = 1


def px(n):
    return round(n * FACTOR)


def fuente(n, negrita=False):
    return ("Segoe UI", -px(n), "bold" if negrita else "normal")


def bloque(padre, color=PANEL, borde=False, **kw):
    return tk.Frame(padre, bg=color, highlightthickness=int(borde), highlightbackground=LINEA, **kw)


def etiqueta(padre, texto, tam=14, color=LETRA, bold=False, **kw):
    return tk.Label(padre, text=texto, font=fuente(tam, bold), bg=padre["bg"],
                    fg=color, bd=0, padx=0, pady=0, **kw)


def boton(padre, nombre, accion, primario=False, tam=14, padx=15, pady=9, **kw):
    base, hover, fg = (MENTA, "#86f5de", TINTA) if primario else (ALTO, "#2b3d53", LETRA)
    b = tk.Button(padre, text=nombre, command=accion, bg=base, fg=fg,
                  bd=0, relief="flat", activebackground=hover, activeforeground=fg,
                  font=fuente(tam, True), cursor="hand2", padx=px(padx), pady=px(pady), **kw)
    b.bind("<Enter>", lambda _: b.configure(bg=hover))
    b.bind("<Leave>", lambda _: b.configure(bg=base))
    return b


def campo(padre, valor, **kw):
    return tk.Entry(padre, textvariable=valor, insertbackground=MENTA,
                    highlightcolor=MENTA, highlightbackground=LINEA, highlightthickness=1,
                    bg=FONDO, fg=LETRA, bd=px(8), relief="flat", font=fuente(15), **kw)


def check(padre, texto, variable):
    return tk.Checkbutton(padre, text=texto, font=fuente(14), anchor="w", variable=variable,
                          selectcolor=FONDO, bg=padre["bg"], fg=LETRA, cursor="hand2",
                          activeforeground=MENTA, activebackground=padre["bg"], bd=0, padx=0)


def foto(bgr, zoom=1):
    rgb = Image.fromarray(cv.cvtColor(bgr, cv.COLOR_BGR2RGB))
    if zoom != 1:
        rgb = rgb.resize((round(rgb.width*zoom), round(rgb.height*zoom)), Image.Resampling.LANCZOS)
    return ImageTk.PhotoImage(rgb)


def objetivo(canvas, detalle, limite=3):
    canvas.delete("all")
    w, h = int(canvas["width"]), int(canvas["height"])
    for i in range(w//2 % px(18), w, px(18)):
        for j in range(h//2 % px(18), h, px(18)):
            canvas.create_rectangle(i, j, i+1, j+1, fill="#243348", width=0)
    if detalle is None:
        canvas.create_text(w//2, h//2, text="Ⅱ    Intervención manual", fill=ORO, font=fuente(16, True))
        return
    imagen, (x, y) = detalle
    ih, iw = imagen.shape[:2]
    escala = min(px(limite), (w-px(30))/iw, (h-px(24))/ih)
    canvas.foto = foto(imagen, escala)
    canvas.create_image(w//2, h//2, image=canvas.foto)
    cx, cy = round(w/2+(x-iw/2)*escala), round(h/2+(y-ih/2)*escala)
    r = px(9)
    for color, grosor in ((FONDO, 4), (MENTA, 2)):
        canvas.create_oval(cx-r, cy-r, cx+r, cy+r, outline=color, width=grosor)
    canvas.create_oval(cx-3, cy-3, cx+3, cy+3, fill=MENTA, outline=FONDO)


def insignia(padre):
    c = tk.Canvas(padre, width=px(40), height=px(40), bg=padre["bg"], highlightthickness=0)
    for a, b in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        c.create_line(*[px(i) for i in (20+a*8, 20+b*17, 20+a*17, 20+b*17,
                                         20+a*17, 20+b*8)], fill=MENTA, width=px(3))
    c.create_oval(px(11), px(11), px(29), px(29), width=px(2), outline=MENTA)
    c.create_oval(px(17), px(17), px(23), px(23), fill=MENTA, width=0)
    return c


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
        global FACTOR
        self.root = root
        sx, sy = root.winfo_screenwidth(), root.winfo_screenheight()
        FACTOR = min(max(1, win.u.GetDpiForSystem()/96), sx/1120, (sy-90)/700)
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
        self.estilos()
        self.rutinas = [consulta()]
        errores = 0
        if DATOS.is_dir() and DATOS.resolve() == DATOS:
            for ruta in sorted(DATOS.glob("*.json"), key=lambda p: p.name):
                try:
                    self.rutinas.append(cargar(ruta))
                except (ValueError, OSError, KeyError, TypeError, AttributeError, cv.error):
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
        self.lista = ttk.Combobox(bar, state="readonly", font=fuente(17, True), width=30)
        self.lista.bind("<<ComboboxSelected>>", lambda _: self.elegir(self.lista.current()))
        self.lista.pack(side="left")
        boton(bar, "Editar", self.editar, tam=13).pack(side="left", padx=px(10))
        boton(bar, "●   Grabar clics", lambda: self.iniciar("grabar")).pack(side="right")
        boton(bar, "Probar en práctica", self.practicar).pack(side="right", padx=px(10))
        izq = bloque(self.vista, borde=True)
        izq.pack(side="left", fill="both", expand=True, padx=(0, px(17)))
        cab = bloque(izq)
        cab.pack(fill="x", padx=px(20), pady=px(14))
        etiqueta(cab, "Secuencia", 17, LETRA, True).pack(side="left")
        self.cuenta = etiqueta(cab, "", 13, SUAVE)
        self.cuenta.pack(side="right")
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
        self.cuenta.config(text=f"{len(self.rutina.pasos)} pasos")
        self.rows = []
        for child in self.filas.winfo_children():
            child.destroy()
        for i, paso in enumerate(self.rutina.pasos):
            fila = bloque(self.filas, height=px(40), cursor="hand2")
            fila.pack(fill="x")
            fila.pack_propagate(False)
            bloque(fila, PANEL, width=px(3)).pack(side="left", fill="y")
            etiqueta(fila, f"{i+1:02}", 13, SUAVE, True).pack(side="left", padx=px(16))
            tipo = {"clic":"Clic", "radio":"Selección", "pausa":"Pausa", "ruc":"Escritura", "guardar":"Confirmar"}[paso.tipo]
            color = ORO if paso.tipo == "pausa" else AZUL if paso.tipo == "ruc" else SUAVE
            etiqueta(fila, tipo, 13, color).pack(side="right", padx=px(14))
            nombre = paso.nombre if len(paso.nombre) <= 39 else paso.nombre[:36].rstrip() + "…"
            etiqueta(fila, nombre, 14, LETRA, True, anchor="w").pack(side="left", fill="x", expand=True)
            for w in [fila, *fila.winfo_children()]:
                w.bind("<Button-1>", lambda _, j=i: self.seleccionar(j))
            self.rows.append(fila)
        self.canvas.yview_moveto(0)
        self.seleccionar(0)

    def seleccionar(self, i):
        self.indice = i
        for j, fila in enumerate(self.rows):
            color = SELEC if i == j else PANEL
            fila.config(bg=color)
            for k, w in enumerate(fila.winfo_children()):
                w.config(bg=MENTA if k == 0 and i == j else color)
        paso = self.rutina.pasos[i]
        self.numero.config(text=f"PASO  {i+1:02}")
        detalle = None if paso.tipo == "pausa" else (paso.imagen, paso.punto)
        objetivo(self.preview, detalle)
        texto = paso.nombre if detalle is None else "El círculo marca el punto de clic dentro del recorte."
        if paso.tipo == "radio":
            texto = "Si R.U.C. ya está seleccionado, se omite este clic."
        if paso.tipo == "ruc":
            texto = "F8 confirma la escritura de los 13 dígitos. El RUC no se guarda en la rutina."
        if paso.tipo == "guardar":
            texto = "Revisa el destino. F8 abre el diálogo para que elijas dónde guardar."
        self.descripcion.config(text=texto)
        self.desde_ui.config(text=f"Empezar en el paso {i+1:02} seleccionado")

    def editar(self):
        menu = tk.Menu(self.root, tearoff=False, font=fuente(14))
        menu.add_command(label="Renombrar rutina…", command=lambda: self.cambiar("nombre"))
        menu.add_command(label="Editar descripción del paso…", command=lambda: self.cambiar("paso"))
        menu.add_command(label="Insertar pausa después…", command=lambda: self.cambiar("pausa"))
        menu.add_command(label="Quitar paso seleccionado", command=lambda: self.cambiar("quitar"))
        menu.tk_popup(*self.root.winfo_pointerxy())

    def cambiar(self, opcion):
        from copy import copy
        copia = self.rutina.archivo is None
        rutina = Rutina(self.rutina.nombre + (" · copia" if copia else ""),
                        [copy(p) for p in self.rutina.pasos], self.rutina.archivo)
        pos = self.indice
        if opcion == "quitar":
            if len(rutina.pasos) == 1:
                return messagebox.showinfo("Vision Bot", "La rutina requiere al menos un paso.")
            if not messagebox.askyesno("Editar rutina", f"¿Quitar el paso {pos+1}?"):
                return
            rutina.pasos.pop(pos)
            pos = min(pos, len(rutina.pasos)-1)
        else:
            textos = {"nombre": ("Nombre de la rutina", rutina.nombre),
                      "paso": ("Descripción del paso", rutina.pasos[pos].nombre),
                      "pausa": ("¿Qué necesitas hacer durante la pausa?", "")}
            pregunta, inicial = textos[opcion]
            texto = simpledialog.askstring("Editar rutina", pregunta, initialvalue=inicial, parent=self.root)
            if not texto or not texto.strip():
                return
            if opcion == "nombre":
                rutina.nombre = texto.strip()[:55]
            elif opcion == "paso":
                rutina.pasos[pos].nombre = texto.strip()[:110]
            else:
                pos += 1
                rutina.pasos.insert(pos, Paso(texto.strip()[:110], tipo="pausa"))
        try:
            rutina.guardar()
        except (ValueError, OSError) as e:
            return messagebox.showerror("No se guardó", str(e))
        idx = self.lista.current()
        if copia:
            self.rutinas.append(rutina)
            idx = len(self.rutinas)-1
        else:
            self.rutinas[idx] = rutina
        self.elegir(idx)
        self.seleccionar(pos)
        self.estado("Guardado en datos." if not copia else "Guardado como copia. Se conserva la rutina de ejemplo.")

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
        check(a, "Autorizo enviar la ventana elegida a mi Colab", self.consentir).pack(fill="x", pady=px(14))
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
            ("03   Sin conexión", "Puedes seguir grabando y ejecutando rutinas con OpenCV en tu PC.")]:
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
        if not self.servidor or not self.servidor.vision:
            self.conectar()
            return self.estado("Comprueba que el modelo tenga visión y vuelve a iniciar.", ORO)
        if not 1 <= len(meta) <= 1200:
            return self.estado("Escribe un objetivo de hasta 1200 caracteres.", ORO)
        if not self.consentir.get():
            return self.estado("Autoriza el envío a Colab para usar el asistente.", ORO)
        self.consentir.set(False)
        self.iniciar("ia", meta=meta, modelo=self.servidor.modelo, limite=self.limite.get())

    def lanzar(self):
        desde = self.indice if self.desde.get() else 0
        dato = self.ruc.get().strip()
        if any(p.tipo == "ruc" for p in self.rutina.pasos[desde:]):
            if not (dato.isascii() and dato.isdigit() and len(dato) == 13):
                return self.estado("Introduce los 13 dígitos del RUC para iniciar.", ORO)
        self.iniciar("rutina", rutina=self.rutina, automatico=self.auto.get(), ruc=dato, desde=desde)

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
        self.sesion = None
        self.aviso.win.destroy()
        self.aviso = None
        if self.demo:
            self.demo.destroy()
            self.demo = None
        self.root.deiconify()
        self.root.lift()
        if isinstance(res, Rutina):
            self.rutinas.append(res)
            self.elegir(len(self.rutinas)-1)
            self.estado("Grabación guardada. Revisa los recortes antes de reproducir.")
        elif isinstance(res, Exception):
            if modo == "rutina" and indice is not None:
                self.seleccionar(indice)
                self.desde.set(True)
            if modo == "ia":
                self.conectar()
            self.estado("Se detuvo la sesión. Revisa el último paso.", ORO)
            messagebox.showwarning("Vision Bot", str(res)[:450], parent=self.root)
        else:
            self.estado(str(res))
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
