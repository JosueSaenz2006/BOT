"""Panel nativo de Windows. Tk vive en el hilo principal y las sesiones en otro hilo."""
from dataclasses import replace
import os
from queue import Queue, Empty
import threading
import tkinter as tk
from tkinter import filedialog, ttk

import cv2 as cv

import agente
import asistente
import autodidacta
import entrenamiento
import recortes
import rutinas
import skills as sk
import vision
import windows as win
from motor import Sesion, Detenido
from rutinas import (ESCRITURAS, TECLAS, TIPOS, VISUALES, Rutina, Paso,
                     consulta, practica, cargar, recordar, clave)

import estilo
from estilo import (FONDO, PANEL, ALTO, LINEA, LETRA, SUAVE, MENTA, TINTA, AZUL, ORO, ROJO, SELEC,
                    px, fuente, bloque, etiqueta, boton, campo, check, foto, objetivo, insignia,
                    menu_contextual, abrir_menu)
from edicion import EditorPaso, EditorJSON, CrearRutina, TransformadorImagen, EditorSkill
from navegacion import Navegacion, GestorRutinas, CopiarFases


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
        self.ancho, self.alto = px(680), px(208)
        root.minsize(self.ancho, self.alto)
        root.title("Vision Bot   ·   Sesión en curso")
        root.attributes("-topmost", True)
        root.geometry(f"{self.ancho}x{self.alto}+14+14")
        cuerpo = bloque(pagina, PANEL, borde=True)
        cuerpo.pack(fill="both", expand=True, padx=px(8), pady=px(8))
        pie = bloque(cuerpo)
        pie.pack(side="bottom", fill="x", padx=px(14), pady=(0, px(9)))
        boton(pie, "Finalizar · F12", panel.cancelar, tam=12, padx=10, pady=5).pack(side="right")
        self.btn_pausa = boton(pie, "Pausar · F10", panel.pausar_reanudar, tam=12, padx=10, pady=5)
        self.btn_pausa.pack(side="right", padx=(0, px(6)))
        self.btn_iniciar = boton(pie, "▶ Iniciar · F8", panel.iniciar_confirmar, True, tam=12, padx=11, pady=5)
        self.btn_iniciar.pack(side="right", padx=(0, px(6)))
        self.posicion = etiqueta(pie, "", 12, SUAVE, anchor="w")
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
            if "Grabando" in titulo:
                self.posicion.config(text="F9 guarda la grabación")
            elif "pausa" in titulo.lower():
                self.posicion.config(text="F8/F10 Reanudar · F12 Finalizar")
            else:
                self.posicion.config(text="F8 Iniciar · F10 Pausar · F12 Finalizar")
        if hasattr(self, "btn_pausa"):
            self.btn_pausa.config(
                text="Reanudar · F10" if "pausa" in titulo.lower() else "Pausar · F10"
            )
        if hasattr(self, "btn_iniciar"):
            if "pausa" in titulo.lower():
                self.btn_iniciar.config(text="▶ Reanudar · F8")
            elif detalle is not None:
                self.btn_iniciar.config(text="▶ Confirmar · F8")
            else:
                self.btn_iniciar.config(text="▶ Iniciar · F8")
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
        self.escritorio = tk.BooleanVar(value=True)
        self.servidor = None
        self.conectando = False
        self.generando_skill = False
        self.url_colab = tk.StringVar(value=asistente.BASE_URL)
        self.modelo_colab = tk.StringVar()
        self.agente_autodidacta = tk.BooleanVar(value=True)
        self.progreso = sk.cargar_progreso()
        self.skills = sk.cargar_todos()
        self.skill_indice = 0
        self.limite = tk.StringVar(value="Auto progresivo")
        self.destino_agente = tk.StringVar()
        self.nombres_agente = tk.StringVar()
        self.agente_auto = tk.BooleanVar(value=True)
        self.agente_progresivo = tk.BooleanVar(value=True)
        self.agente_escritorio = tk.BooleanVar(value=True)
        self.consentir = tk.BooleanVar()
        self.aprender_ia = tk.BooleanVar(value=True)
        self.cfg_agente = agente.cargar_config_agente()
        self.calidad_ia = tk.StringVar(value=self.cfg_agente["calidad_imagen"])
        self.temperatura_ia = tk.StringVar(value=f"{self.cfg_agente['temperatura']:g}")
        self.herramientas_ia = {
            k: tk.BooleanVar(value=bool(self.cfg_agente["herramientas"].get(k, v)))
            for k, v in agente.HERRAMIENTAS_DEFECTO.items()
        }
        self.retorno_captura = None
        self._arrastre_fila = None
        self._marca_arrastre = None
        self.estilos()
        self.rutinas = []
        errores = 0
        if rutinas.DATOS.is_dir() and rutinas.DATOS.resolve() == rutinas.DATOS:
            for ruta in sorted(rutinas.DATOS.glob("*.json"), key=lambda p: p.name):
                if ruta.name in rutinas.NO_RUTINAS:
                    continue
                try:
                    self.rutinas.append(cargar(ruta))
                except (ValueError, OSError, KeyError, TypeError, AttributeError, cv.error, RecursionError):
                    errores += 1
        if not rutinas.ejemplo_oculto() or not self.rutinas:
            self.rutinas.insert(0, consulta())
        vistos = []
        for rut in self.rutinas:
            if clave(rut.nombre) in {clave(n) for n in vistos}:
                rut.nombre = rutinas.nombre_disponible(rut.nombre, vistos)
            vistos.append(rut.nombre)
        self.preparar_vistas()
        self.cabecera()
        self.pie()
        self.cuerpo = bloque(self.principal, FONDO)
        self.cuerpo.pack(fill="both", expand=True, padx=px(29), pady=(px(19), px(21)))
        self.rutinas_ui()
        self.ia_ui()
        self.skills_ui()
        self.prompt_ui()
        self.atajos_movilidad()
        self.soltar = win.SoltarArchivos(root, lambda rutas: self.eventos.put(("archivos", rutas)))
        self.tab(0)
        self.elegir(0)
        self.refrescar_skills_ui()
        if errores:
            self.estado(f"No se pudieron cargar {errores} rutinas. Se conservaron los archivos.", ORO)
        threading.Thread(target=self.detectar, daemon=True).start()
        self._tick = root.after(45, self.actualizar)
        root.bind("<Destroy>", self._cancelar_tick, add="+")

    def _cancelar_tick(self, event):
        if event.widget is self.root and getattr(self, "_tick", None):
            try:
                self.root.after_cancel(self._tick)
            except tk.TclError:
                pass
            self._tick = None

    def hwnd_propio(self):
        return win.raiz(self.root.winfo_id())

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
        for i, t in enumerate(("Rutinas", "Agente IA", "Skills", "Prompt y Herramientas")):
            b = etiqueta(cab, t, 15, SUAVE, True, cursor="hand2")
            b.pack(side="left", padx=(px(34 if i == 0 else 22), 0))
            b.bind("<Button-1>", lambda _, n=i: self.tab(n))
            self.tabs.append(b)
        self.gpu = etiqueta(cab, "Comprobando OpenCL…", 13, SUAVE)
        self.gpu.pack(side="right")
        bloque(self.principal, LINEA, height=1).pack(fill="x")

    def pie(self):
        pie = bloque(self.principal)
        pie.pack(side="bottom", fill="x")
        etiqueta(pie, "F12   Finalizar", 13, ROJO, True).pack(side="right", padx=px(25))
        etiqueta(pie, "F8   Iniciar/Reanudar      F9   Guardar      F10   Pausar", 13, SUAVE).pack(side="right")
        self.estado_ui = etiqueta(pie, "●   Listo  ·  Arrastra imágenes o haz clic derecho en un paso", 13, MENTA, anchor="w")
        self.estado_ui.pack(fill="x", padx=px(29), pady=px(11))

    def detectar(self):
        self.eventos.put(("gpu", vision.iniciar_opencl()))

    def estado(self, texto, color=MENTA):
        self.estado_ui.config(text=texto, fg=color)

    def tab(self, n):
        vistas = (self.vista, self.ia, self.skills_vista, self.prompt_vista)
        for i, cont in enumerate(vistas):
            cont.pack_forget()
            self.tabs[i].config(fg=MENTA if i == n else SUAVE)
        vistas[n].pack(fill="both", expand=True)
        if n == 1:
            self.actualizar_progreso_ui()
            if not self.servidor:
                self.conectar()
        if n == 2:
            self.refrescar_skills_ui()
        if n == 3:
            self.refrescar_ranking_flujos_ui()

    def rutinas_ui(self):
        self.vista = bloque(self.cuerpo, FONDO)
        bar = bloque(self.vista, FONDO)
        bar.pack(fill="x", pady=(0, px(18)))
        self.lista = ttk.Combobox(bar, state="readonly", font=fuente(16, True), width=21)
        self.lista.bind("<<ComboboxSelected>>", lambda _: self._elegir_desde_combo())
        self.lista.bind("<Button-3>", self.menu_rutina)
        self.lista.pack(side="left")
        boton(bar, "+ Nueva", lambda: CrearRutina(self), tam=13, padx=10).pack(side="left", padx=(px(8), 0))
        boton(bar, "Rutina", self.gestionar_rutina, tam=13, padx=10).pack(side="left", padx=(px(6), 0))
        boton(bar, "Todas", self.abrir_gestor_rutinas, tam=13, padx=10).pack(side="left", padx=(px(6), 0))
        boton(bar, "{ } JSON", self.editar_json, tam=13, padx=10).pack(side="left", padx=(px(6), 0))
        boton(bar, "✂  500×500", self.abrir_transformador, tam=13, padx=10).pack(side="left", padx=(px(6), 0))
        boton(bar, "●  Grabar", self.grabar_clics, tam=13, padx=12).pack(side="right")
        boton(bar, "Práctica", self.practicar, tam=13, padx=12).pack(side="right", padx=(0, px(8)))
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
        top.pack(fill="x", padx=px(20), pady=px(12))
        etiqueta(top, "Objetivo visual", 16, LETRA, True).pack(side="left")
        self.numero = etiqueta(top, "", 13, MENTA, True)
        self.numero.pack(side="right")
        self.preview = tk.Canvas(p, width=px(393), height=px(106), bg=FONDO, highlightthickness=0)
        self.preview.pack()
        self.preview.bind("<Button-1>", self.punto_preview)
        self.preview.bind("<Button-3>", self.menu_preview)
        self.descripcion = etiqueta(p, "", 13, SUAVE, wraplength=px(390), anchor="w", justify="left", height=2)
        self.descripcion.pack(fill="x", padx=px(20), pady=px(8))
        op = bloque(der, borde=True)
        op.pack(fill="both", expand=True, pady=(px(12), 0))
        dentro = bloque(op)
        dentro.pack(fill="both", expand=True, padx=px(20), pady=px(14))
        self.iniciar_ui = boton(dentro, "▶    Iniciar rutina", self.lanzar, True, 16, pady=10)
        self.iniciar_ui.pack(side="bottom", fill="x")
        self.dato = bloque(dentro)
        etiqueta(self.dato, "RUC de la empresa", 14, LETRA, True).pack(side="left")
        campo(self.dato, self.ruc, width=17).pack(side="right")
        self.desde_ui = check(dentro, "Empezar en el paso seleccionado", self.desde)
        self.desde_ui.pack(fill="x", pady=(px(6), px(4)))
        check(dentro, "Clics automáticos entre pausas", self.auto).pack(fill="x", pady=(0, px(4)))
        check(dentro, "Toda la pantalla (diálogos y fuera del navegador)", self.escritorio).pack(fill="x")
        etiqueta(dentro, "Clic derecho en un paso para editar o mover · Arrastra filas para reordenar.",
                 12, SUAVE, wraplength=px(390), justify="left").pack(anchor="w", pady=(px(6), 0))

    def atajos_movilidad(self):
        self.root.bind("<Up>", lambda e: self._nav_tecla(e, -1))
        self.root.bind("<Down>", lambda e: self._nav_tecla(e, 1))
        self.root.bind("<Alt-Up>", lambda e: self._mover_tecla(e, -1))
        self.root.bind("<Alt-Down>", lambda e: self._mover_tecla(e, 1))
        self.root.bind("<Control-Up>", lambda e: self._mover_tecla(e, -1))
        self.root.bind("<Control-Down>", lambda e: self._mover_tecla(e, 1))
        self.root.bind("<F2>", self._editar_tecla)
        self.root.bind("<Delete>", self._quitar_tecla)
        self.root.bind("<Control-d>", self._duplicar_tecla)
        self.root.bind("<Control-D>", self._duplicar_tecla)

    def _en_lista_principal(self):
        if self.sesion or len(self.vistas) != 1 or not self.vista.winfo_ismapped() or not self.rows:
            return False
        foco = self.root.focus_get()
        return not isinstance(foco, (tk.Entry, tk.Text, ttk.Combobox))

    def _nav_tecla(self, _, delta):
        if self._en_lista_principal():
            self.mostrar_fila(self.indice + delta)
            return "break"

    def _mover_tecla(self, _, delta):
        if self._en_lista_principal():
            self.mover(delta)
            return "break"

    def _editar_tecla(self, _):
        if self._en_lista_principal():
            self.editar_paso()
            return "break"

    def _quitar_tecla(self, _):
        if self._en_lista_principal():
            self.quitar()
            return "break"

    def _duplicar_tecla(self, _):
        if self._en_lista_principal():
            self.duplicar()
            return "break"

    def rueda(self, e):
        if len(self.vistas) == 1 and self.vista.winfo_ismapped() and self.filas.winfo_height() > self.canvas.winfo_height():
            self.canvas.yview_scroll(-int(e.delta/120), "units")

    def abrir_transformador(self, inicial=None):
        TransformadorImagen(self, inicial=inicial)

    def transformar_paso(self, idx=None):
        if not self.rows:
            return
        i = self.indice if idx is None else idx
        self.seleccionar(i)
        paso = self.rutina.pasos[i]
        inicial = paso if paso.imagen is not None else None
        modo = recortes.LIBRE if inicial is not None else recortes.CUADRADO

        def aplicar(nuevo):
            if vision.sin_detalle(nuevo.imagen):
                return self.informar("Recorte sin detalle", "El botón necesita texto o un icono distinguible.")
            r = self.borrador()
            actual = r.pasos[i]
            actual.imagen = nuevo.imagen
            actual.punto = nuevo.punto
            if actual.tipo not in VISUALES:
                actual.tipo = "clic"
            self.guardar_cambio(r, i)

        TransformadorImagen(self, inicial=inicial, recibir=aplicar, modo=modo)

    def rutinas_para_ia(self):
        return [r for r in self.rutinas if r.visible_ia]

    def _indices_combo(self, actual=None):
        indices = [i for i, r in enumerate(self.rutinas) if not r.oculta]
        if not indices:
            indices = list(range(len(self.rutinas)))
        if actual is not None and 0 <= actual < len(self.rutinas) and actual not in indices:
            indices.append(actual)
        return indices

    def _elegir_desde_combo(self):
        pos = self.lista.current()
        mapa = getattr(self, "_mapa_combo", [])
        if 0 <= pos < len(mapa):
            self.elegir(mapa[pos])

    def elegir(self, idx):
        idx = min(max(0, idx), len(self.rutinas) - 1)
        self._mapa_combo = self._indices_combo(idx)
        self.lista.configure(values=[self.rutinas[i].nombre for i in self._mapa_combo])
        self.lista.current(self._mapa_combo.index(idx))
        self.rutina = self.rutinas[idx]
        self.auto.set(False)
        self.desde.set(False)
        self.dato.pack_forget()
        if any(p.tipo == "ruc" for p in self.rutina.pasos):
            self.dato.pack(before=self.desde_ui, fill="x", pady=(0, px(4)))
        total = len(self.rutina.pasos)
        self.cuenta.config(text=f"{total} paso" if total == 1 else f"{total} pasos")
        self.rows = []
        self._arrastre_fila = None
        for child in self.filas.winfo_children():
            child.destroy()
        self._marca_arrastre = tk.Frame(self.filas, bg=MENTA, height=2)
        for i, paso in enumerate(self.rutina.pasos):
            fila = bloque(self.filas, height=px(34), cursor="hand2")
            fila.pack(fill="x")
            fila.pack_propagate(False)
            bloque(fila, PANEL, width=px(3)).pack(side="left", fill="y")
            etiqueta(fila, f"{i+1:02}", 13, SUAVE, True).pack(side="left", padx=px(16))
            tipo = TIPOS[paso.tipo]
            if paso.tipo in ("pausa", "aprender", "punto"):
                color = ORO
            elif paso.tipo in ("ruc", "arrastrar", "tecla"):
                color = AZUL
            elif paso.tipo in ("doble_clic", "clic_derecho"):
                color = MENTA
            else:
                color = SUAVE
            etiqueta(fila, tipo, 13, color).pack(side="right", padx=px(14))
            nombre = paso.nombre if len(paso.nombre) <= 38 else paso.nombre[:35].rstrip() + "…"
            etiqueta(fila, nombre, 14, LETRA, True, anchor="w").pack(side="left", fill="x", expand=True)
            for w in [fila, *fila.winfo_children()]:
                w.bind("<ButtonPress-1>", lambda e, j=i: self._iniciar_arrastre_fila(e, j))
                w.bind("<B1-Motion>", self._mover_arrastre_fila)
                w.bind("<ButtonRelease-1>", self._soltar_arrastre_fila)
                w.bind("<Double-Button-1>", lambda _: self.editar_paso())
                w.bind("<Button-3>", lambda e, j=i: self.menu_paso(e, j))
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
            etiqueta(self.filas, "Añade el primer botón", 18, LETRA, True).pack(pady=(px(72), px(9)))
            etiqueta(self.filas, "Usa + Paso, escribe una lista o arrastra una imagen aquí.", 14, SUAVE).pack()
            boton(self.filas, "Añadir por nombres", lambda: CrearRutina(self, True)).pack(pady=px(15))
            self.numero.config(text="SIN PASOS")
            self.preview.config(cursor="arrow")
            objetivo(self.preview, None, vacio="Sin objetivo")
            self.descripcion.config(text="Aquí verás la imagen y el punto de clic de cada botón.")

    def _iniciar_arrastre_fila(self, event, idx):
        self.seleccionar(idx)
        self._arrastre_fila = {"origen": idx, "y0": event.y_root, "activo": False, "destino": idx}

    def _mover_arrastre_fila(self, event):
        st = self._arrastre_fila
        if not st or len(self.rows) < 2:
            return
        if not st["activo"] and abs(event.y_root - st["y0"]) > px(6):
            st["activo"] = True
            self.canvas.config(cursor="fleur")
        if not st["activo"]:
            return
        destino = len(self.rows) - 1
        y_rel = event.y_root - self.filas.winfo_rooty()
        for j, fila in enumerate(self.rows):
            centro = fila.winfo_y() + fila.winfo_height() // 2
            if y_rel < centro:
                destino = j
                break
        st["destino"] = destino
        if self._marca_arrastre is not None:
            fila_ref = self.rows[destino]
            y_linea = fila_ref.winfo_y() if destino <= st["origen"] else fila_ref.winfo_y() + fila_ref.winfo_height() - 2
            self._marca_arrastre.place(x=0, y=max(0, y_linea), relwidth=1, height=2)
            self._marca_arrastre.lift()

    def _soltar_arrastre_fila(self, _):
        st = self._arrastre_fila
        self._arrastre_fila = None
        self.canvas.config(cursor="")
        if self._marca_arrastre is not None:
            self._marca_arrastre.place_forget()
        if st and st["activo"] and st["destino"] != st["origen"]:
            self.mover_a(st["destino"])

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
        titulo = {"pausa": "Ⅱ   Intervención manual", "aprender": "Enseñar con F8",
                  "espera": "Espera sin clic", "punto": "Punto fijo",
                  "tecla": f"⌨   {TECLAS.get(paso.tecla, paso.tecla)}"}.get(paso.tipo, "")
        objetivo(self.preview, detalle, vacio=titulo)
        demora = "1–2,5 s al azar" if paso.espera_aleatoria else f"{paso.espera:g} s fijos"
        texto = f"X {paso.punto[0]}   Y {paso.punto[1]}   ·   {demora}   ·   Clic en imagen para ajustar."
        if paso.tipo == "doble_clic":
            texto = f"Doble clic · X {paso.punto[0]}  Y {paso.punto[1]}   ·   {demora}."
        elif paso.tipo == "clic_derecho":
            texto = f"Clic derecho · X {paso.punto[0]}  Y {paso.punto[1]}   ·   {demora}."
        elif paso.tipo == "arrastrar":
            d = paso.destino or (0, 0)
            texto = f"Arrastrar desde X {paso.punto[0]}, Y {paso.punto[1]} → soltar en X {d[0]}, Y {d[1]}."
        elif paso.tipo == "tecla":
            texto = f"Enviar {TECLAS.get(paso.tecla, paso.tecla)}   ·   {demora}."
        elif paso.tipo == "pausa":
            texto = paso.nombre
        elif paso.tipo == "punto":
            texto = f"Posición  X {paso.posicion[0]}   Y {paso.posicion[1]}   ·   {demora}   ·   Requiere F8."
        elif paso.tipo == "espera":
            texto = f"Espera {paso.espera:g} segundos antes de continuar."
        elif paso.tipo == "aprender":
            texto = "Apunta al botón durante la primera ejecución y pulsa F8. Se guardará al confirmar."
        elif paso.tipo == "radio":
            texto = "Si R.U.C. ya está seleccionado, se omite este clic."
        elif paso.tipo == "ruc":
            texto = f"{ESCRITURAS[paso.escritura]}   ·   {demora}\nF8 confirma el RUC. No se guarda en la rutina."
        elif paso.tipo == "texto":
            texto = f"{ESCRITURAS[paso.escritura]}   ·   {demora}\nF8 confirma la escritura de «{paso.texto[:33]}»."
        elif paso.tipo == "guardar":
            texto = "Revisa el destino. F8 abre el diálogo para guardar el archivo."
        self.descripcion.config(text=texto)
        self.desde_ui.config(text=f"Empezar en el paso {i+1:02} seleccionado")

    def menu_paso(self, event, idx):
        self.seleccionar(idx)
        ultimo = len(self.rows) - 1
        m = menu_contextual(self.root)
        m.add_command(label="Editar paso", command=self.editar_paso)
        m.add_command(label="✂  Recortar / transformar imagen…", command=lambda: self.transformar_paso(idx))
        m.add_command(label="Renombrar paso…", command=lambda: self.renombrar_paso(idx))
        m.add_separator()
        m.add_command(label="Añadir paso después", command=lambda: EditorPaso(self, True))
        m.add_command(label="Duplicar paso", command=self.duplicar)
        m.add_separator()
        m.add_command(label="Subir  (↑)", command=lambda: self.mover(-1),
                      state="disabled" if idx == 0 else "normal")
        m.add_command(label="Bajar  (↓)", command=lambda: self.mover(1),
                      state="disabled" if idx == ultimo else "normal")
        m.add_command(label="Mover al inicio", command=lambda: self.mover_a(0),
                      state="disabled" if idx == 0 else "normal")
        m.add_command(label="Mover al final", command=lambda: self.mover_a(ultimo),
                      state="disabled" if idx == ultimo else "normal")
        m.add_separator()
        m.add_command(label="▶  Iniciar desde este paso", command=self.iniciar_desde_aqui)
        m.add_command(label="Quitar paso", command=self.quitar)
        abrir_menu(m, event.x_root, event.y_root)

    def menu_preview(self, event):
        if not self.rows:
            return
        paso = self.rutina.pasos[self.indice]
        m = menu_contextual(self.root)
        m.add_command(label="Editar paso", command=self.editar_paso)
        m.add_command(label="✂  Recortar / transformar imagen…", command=self.transformar_paso)
        if paso.imagen is not None:
            m.add_separator()
            m.add_command(label="Centrar punto de clic", command=self.centrar_paso_actual)
            m.add_command(label="Guardar imagen PNG como…", command=self.exportar_paso_actual)
        abrir_menu(m, event.x_root, event.y_root)

    def menu_rutina(self, event):
        m = menu_contextual(self.root)
        m.add_command(label="Gestor de todas las rutinas…", command=self.abrir_gestor_rutinas)
        m.add_command(label="Copiar fases a otra rutina…", command=lambda: self.abrir_copiar_fases(self.rutina))
        m.add_separator()
        m.add_command(label="Renombrar rutina", command=lambda: self.renombrar(False))
        m.add_command(label="Guardar una copia", command=lambda: self.renombrar(True))
        m.add_command(label="Editar JSON", command=self.editar_json)
        etiqueta_ia = "Quitar visibilidad para IA" if self.rutina.visible_ia else "Dejar visible para IA"
        m.add_command(label=etiqueta_ia, command=lambda: self.alternar_visible_ia(self.rutina))
        if self.rutina.archivo:
            m.add_separator()
            etiqueta_oc = "Mostrar en desplegable" if self.rutina.oculta else "Ocultar del desplegable"
            m.add_command(label=etiqueta_oc, command=lambda: self.alternar_oculta(self.rutina))
            m.add_command(label="Recargar desde JSON", command=self.recargar)
            m.add_command(label="Archivar rutina (papelera)", command=self.archivar)
            m.add_command(label="Eliminar rutina definitivamente", command=self.eliminar_rutina)
        elif len(self.rutinas) > 1:
            m.add_separator()
            m.add_command(label="Ocultar ejemplo integrado", command=self.ocultar_ejemplo)
        if rutinas.ejemplo_oculto():
            m.add_separator()
            m.add_command(label="Mostrar ejemplo «Consulta por RUC»", command=self.restaurar_ejemplo)
        abrir_menu(m, event.x_root, event.y_root)

    def abrir_gestor_rutinas(self):
        GestorRutinas(self)

    def abrir_copiar_fases(self, origen=None):
        CopiarFases(self, origen=origen or self.rutina)

    def alternar_visible_ia(self, rut):
        nuevo = not rut.visible_ia
        if rut.archivo is None:
            try:
                rutinas.fijar_ejemplo_visible_ia(nuevo)
            except OSError as e:
                return self.informar("No se pudo guardar la preferencia", str(e)[:320])
            rut.visible_ia = nuevo
        else:
            copia = rut.copia()
            copia.visible_ia = nuevo
            try:
                copia.guardar()
            except (ValueError, OSError, cv.error) as e:
                return self.informar("No se guardó el cambio", str(e)[:320])
            for i, item in enumerate(self.rutinas):
                if item.archivo == rut.archivo:
                    self.rutinas[i] = copia
                    if self.rutina.archivo == rut.archivo:
                        self.rutina = copia
                    break
        self.estado(f"«{rut.nombre}» {'visible para el modelo IA' if nuevo else 'excluida del modelo IA'}.")

    def alternar_oculta(self, rut):
        if rut.archivo is None:
            return self.ocultar_ejemplo()
        nuevo = not rut.oculta
        copia = rut.copia()
        copia.oculta = nuevo
        try:
            copia.guardar()
        except (ValueError, OSError, cv.error) as e:
            return self.informar("No se guardó el cambio", str(e)[:320])
        actual_idx = 0
        for i, item in enumerate(self.rutinas):
            if item.archivo == rut.archivo:
                self.rutinas[i] = copia
                if self.rutina.archivo == rut.archivo:
                    self.rutina = copia
                    actual_idx = i
                break
        if self.rutina.archivo == rut.archivo and nuevo:
            visibles = [i for i, item in enumerate(self.rutinas) if not item.oculta]
            self.elegir(visibles[0] if visibles else 0)
        else:
            pos = next((i for i, item in enumerate(self.rutinas)
                        if item is self.rutina or (self.rutina.archivo and item.archivo == self.rutina.archivo)), 0)
            self.elegir(pos)
        self.estado(f"«{rut.nombre}» {'oculta del desplegable' if nuevo else 'visible en el desplegable'}.")

    def renombrar_paso(self, idx=None):
        if not self.rows:
            return
        i = self.indice if idx is None else idx
        actual = self.rutina.pasos[i]

        def guardar(nuevo_nombre):
            r = self.borrador()
            r.pasos[i].nombre = nuevo_nombre
            self.guardar_cambio(r, i)

        self.informar("Renombrar paso", "Escribe el nuevo nombre o instrucción para este paso.",
                      guardar, "Guardar", inicial=actual.nombre)

    def centrar_paso_actual(self):
        if not self.rows:
            return
        paso = self.rutina.pasos[self.indice]
        if paso.imagen is None:
            return
        h, w = paso.imagen.shape[:2]
        r = self.borrador()
        r.pasos[self.indice].punto = (w // 2, h // 2)
        self.guardar_cambio(r, self.indice)

    def exportar_paso_actual(self):
        if not self.rows:
            return
        paso = self.rutina.pasos[self.indice]
        if paso.imagen is None:
            return
        ruta = filedialog.asksaveasfilename(
            title="Guardar imagen PNG (≤ 500×500 · ≤ 1 MB)",
            defaultextension=".png",
            initialfile=recortes.limpiar_nombre(paso.nombre) + ".png",
            filetypes=[("Imagen PNG", "*.png")],
        )
        if not ruta:
            return
        try:
            guardado, peso = recortes.guardar_en(paso, ruta)
            self.estado(f"Guardado: {guardado.name} ({recortes.formato_peso(peso)}).")
        except (ValueError, OSError, cv.error) as exc:
            self.informar("No se pudo guardar", str(exc))

    def iniciar_desde_aqui(self):
        self.desde.set(True)
        self.lanzar()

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
        return rutinas.nombre_disponible(nombre, [r.nombre for r in self.rutinas])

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
        self.mover_a(self.indice + direccion)

    def mover_a(self, destino):
        if 0 <= destino < len(self.rows) and destino != self.indice:
            r = self.borrador()
            r.pasos.insert(destino, r.pasos.pop(self.indice))
            self.guardar_cambio(r, destino)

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

    def _quitar_rutina_actual(self, mensaje):
        pos = next((i for i, item in enumerate(self.rutinas)
                    if item is self.rutina or (self.rutina.archivo and item.archivo == self.rutina.archivo)), 0)
        self.rutinas.pop(pos)
        if not self.rutinas:
            rutinas.fijar_ejemplo_oculto(False)
            self.rutinas.append(consulta())
        visibles = [i for i, r in enumerate(self.rutinas) if not r.oculta]
        self.elegir(visibles[0] if visibles else 0)
        self.estado(mensaje)

    def archivar(self):
        def confirmar():
            try:
                self.rutina.archivar()
            except (ValueError, OSError) as e:
                return self.informar("No se archivó", str(e)[:320])
            self._quitar_rutina_actual("Rutina archivada en datos/papelera. Los recortes compartidos se conservan.")

        self.informar("Archivar rutina", f"¿Mover «{self.rutina.nombre}» a datos/papelera?", confirmar, "Archivar")

    def eliminar_rutina(self):
        if self.rutina.archivo is None:
            return self.ocultar_ejemplo()

        def confirmar():
            try:
                self.rutina.eliminar()
            except (ValueError, OSError) as e:
                return self.informar("No se eliminó", str(e)[:320])
            self._quitar_rutina_actual("Rutina eliminada de datos/. Los recortes compartidos se conservan.")

        self.informar(
            "Eliminar rutina",
            f"¿Eliminar definitivamente «{self.rutina.nombre}»?\nSe borrará su archivo JSON de datos/.",
            confirmar,
            "Eliminar",
        )

    def ocultar_ejemplo(self):
        if self.rutina.archivo is not None:
            return
        if len(self.rutinas) <= 1:
            return self.informar("Ejemplo integrado", "Crea o conserva al menos otra rutina antes de ocultar este ejemplo.")

        def confirmar():
            try:
                rutinas.fijar_ejemplo_oculto(True)
            except OSError as e:
                return self.informar("No se pudo guardar la preferencia", str(e)[:320])
            self._quitar_rutina_actual("Ejemplo «Consulta por RUC» oculto. Puedes restaurarlo desde el menú Rutina.")

        self.informar(
            "Ocultar ejemplo integrado",
            "¿Quitar el ejemplo integrado «Consulta por RUC» de la lista?\nPodrás volver a mostrarlo cuando quieras desde el menú Rutina.",
            confirmar,
            "Ocultar",
        )

    def restaurar_ejemplo(self):
        if not any(r.archivo is None for r in self.rutinas):
            ejemplo_base = consulta()
            if clave(ejemplo_base.nombre) in {clave(r.nombre) for r in self.rutinas}:
                ejemplo_base.nombre = self.nombre_unico(ejemplo_base.nombre + " · ejemplo")
            self.rutinas.insert(0, ejemplo_base)
        try:
            rutinas.fijar_ejemplo_oculto(False)
        except OSError as e:
            return self.informar("No se pudo guardar la preferencia", str(e)[:320])
        self.elegir(0)
        self.estado("Ejemplo integrado restaurado en la lista.")

    def recibir_archivos(self, rutas):
        if self.sesion or not rutas:
            return
        ctrl = self.vista_actual()
        if ctrl is not None and hasattr(ctrl, "recibir_archivos"):
            ctrl.recibir_archivos(rutas)
            return
        imagenes = [p for p in rutas if recortes.es_imagen_soportada(p)]
        if not imagenes:
            return self.estado("Arrastra imágenes PNG, JPG, WebP o BMP para recortarlas a 500×500.", ORO)
        self.abrir_transformador(imagenes[0])

    def ia_ui(self):
        self.ia = bloque(self.cuerpo, FONDO)
        bar = bloque(self.ia, FONDO)
        bar.pack(fill="x", pady=(0, px(8)))
        etiqueta(bar, "Agente autónomo con Skills", 21, LETRA, True).pack(side="left")
        boton(bar, "Comprobar conexión", self.conectar, tam=12, padx=11, pady=5).pack(side="right")
        boton(bar, "⚙ Prompt", lambda: self.tab(3), tam=12, padx=10, pady=5).pack(side="right", padx=(0, px(8)))
        boton(bar, "📂 Entrenamiento", self.abrir_entrenamiento, tam=12, padx=10, pady=5).pack(side="right", padx=(0, px(8)))
        boton(bar, "Skills", lambda: self.tab(2), tam=12, padx=11, pady=5).pack(side="right", padx=(0, px(8)))
        panel = bloque(self.ia, borde=True)
        panel.pack(side="left", fill="both", expand=True, padx=(0, px(16)))
        a = bloque(panel)
        a.pack(fill="both", expand=True, padx=px(20), pady=px(10))
        etiqueta(a, "¿Qué quieres que haga el agente?", 16, LETRA, True).pack(anchor="w")
        etiqueta(a, "Ej.: Saca el certificado del RUC 0190… y guárdalo en C:\\Certificados\\empresa.pdf",
                 12, SUAVE).pack(anchor="w", pady=(px(2), px(4)))
        self.meta = tk.Text(a, width=36, height=2, bg=FONDO, fg=LETRA, padx=px(12), pady=px(6),
                            wrap="word", insertbackground=MENTA, font=fuente(14), relief="flat",
                            highlightthickness=1, highlightbackground=LINEA, highlightcolor=MENTA)
        self.meta.pack(fill="both", expand=True, pady=(0, px(6)))

        fila_dest = bloque(a)
        fila_dest.pack(fill="x", pady=(0, px(4)))
        etiqueta(fila_dest, "Guardar en", 13, LETRA, True).pack(side="left", padx=(0, px(8)))
        campo(fila_dest, self.destino_agente).pack(side="left", fill="x", expand=True, padx=(0, px(8)))
        boton(fila_dest, "Carpeta…", self.elegir_destino_agente, tam=12, padx=10, pady=4).pack(side="right")

        fila_nom = bloque(a)
        fila_nom.pack(fill="x", pady=(0, px(4)))
        etiqueta(fila_nom, "Archivos (opcional)", 12, SUAVE, True).pack(side="left", padx=(0, px(8)))
        campo(fila_nom, self.nombres_agente).pack(side="left", fill="x", expand=True)

        controles = bloque(a)
        controles.pack(fill="x", pady=(0, px(3)))
        etiqueta(controles, "Pasos máximos", 13, LETRA, True).pack(side="left")
        ttk.Combobox(controles, state="readonly", textvariable=self.limite,
                     values=("Auto progresivo", "20", "40", "80", "150", "300", "600", "1000"),
                     font=fuente(12), width=15).pack(side="right")

        check(a, "Aumentar límite automáticamente (+10 pasos al avanzar y sube con el tiempo)",
              self.agente_progresivo).pack(fill="x", pady=0)
        check(a, "Modo autodidacta OpenCV + Colab (analiza flujos, imágenes y pantalla sin atajos)",
              self.agente_autodidacta).pack(fill="x", pady=0)
        check(a, "Ejecución automática (F8 inicia · F10 pausa · F12 finaliza)",
              self.agente_auto).pack(fill="x", pady=0)
        check(a, "Toda la pantalla (navegador, Guardar como, Explorador y otras apps)",
              self.agente_escritorio).pack(fill="x", pady=0)
        check(a, "Aprender pasos como rutina reutilizable sin tokens",
              self.aprender_ia).pack(fill="x", pady=0)
        check(a, "Autorizo enviar capturas de pantalla a mi Colab",
              self.consentir).pack(fill="x", pady=(0, px(5)))
        boton(a, "▶   Iniciar agente", self.pedir, True, 15, pady=6).pack(fill="x")

        der = bloque(self.ia, borde=True, width=px(365))
        der.pack(side="right", fill="y")
        der.pack_propagate(False)
        b = bloque(der)
        b.pack(fill="both", expand=True, padx=px(20), pady=px(14))
        etiqueta(b, "Conexión a Colab", 16, LETRA, True).pack(anchor="w")
        self.conexion_ui = etiqueta(b, "Sin comprobar", 14, SUAVE, True)
        self.conexion_ui.pack(anchor="w", pady=(px(5), px(3)))
        self.info_ia = etiqueta(b, "Comprueba el túnel antes de iniciar. Los skills locales funcionan incluso sin Colab.",
                                12, SUAVE, wraplength=px(315), justify="left")
        self.info_ia.pack(anchor="w")

        fila_url = bloque(b)
        fila_url.pack(fill="x", pady=(px(8), px(4)))
        etiqueta(fila_url, "URL", 12, SUAVE, True).pack(side="left", padx=(0, px(6)))
        campo(fila_url, self.url_colab).pack(side="left", fill="x", expand=True)

        fila_mod = bloque(b)
        fila_mod.pack(fill="x", pady=(0, px(4)))
        etiqueta(fila_mod, "Modelo", 12, SUAVE, True).pack(side="left", padx=(0, px(6)))
        self.combo_modelo = ttk.Combobox(fila_mod, textvariable=self.modelo_colab, state="readonly",
                                         font=fuente(12), values=())
        self.combo_modelo.pack(side="left", fill="x", expand=True)
        self.combo_modelo.bind("<<ComboboxSelected>>", self.cambiar_modelo_colab)

        bloque(b, LINEA, height=1).pack(fill="x", pady=px(8))

        etiqueta(b, "Progresión automática", 14, LETRA, True).pack(anchor="w")
        self.progreso_ui = etiqueta(b, "", 12, MENTA, True, wraplength=px(315), justify="left")
        self.progreso_ui.pack(anchor="w", pady=(px(4), px(2)))
        etiqueta(b, "Escala automáticamente (20 → 30 → 40 → 50 → … → 120) conforme completa tareas.",
                 12, SUAVE, wraplength=px(315), justify="left").pack(anchor="w")
        bloque(b, LINEA, height=1).pack(fill="x", pady=px(8))

        etiqueta(b, "Skills activos", 14, LETRA, True).pack(anchor="w", pady=(0, px(4)))
        self.skills_resumen_ui = etiqueta(b, "", 12, SUAVE, wraplength=px(315), justify="left")
        self.skills_resumen_ui.pack(anchor="w")
        self.actualizar_progreso_ui()

    def cambiar_modelo_colab(self, *_):
        elegido = self.modelo_colab.get().strip()
        if elegido:
            asistente.configurar(modelo=elegido)
            self.conectar()

    def elegir_destino_agente(self):
        carpeta = filedialog.askdirectory(title="Elegir carpeta destino (ej. C:\\...)")
        if carpeta:
            self.destino_agente.set(sk.normalizar_ruta_windows(carpeta))

    def abrir_entrenamiento(self):
        info = entrenamiento.resumen_entrenamiento()
        try:
            os.startfile(info["carpeta"])
        except OSError as exc:
            return self.informar("Carpeta entrenamiento", str(exc))
        self.estado(
            f"Entrenamiento: {info['sesiones']} sesión(es) · {info['muestras_sft']} muestra(s) SFT."
        )

    def actualizar_progreso_ui(self):
        self.progreso = sk.cargar_progreso()
        if hasattr(self, "progreso_ui"):
            self.progreso_ui.config(text=self.progreso.resumen())
        if hasattr(self, "skills_resumen_ui"):
            activos = [s for s in self.skills if s.activo]
            lineas = [f"●  {s.nombre}" for s in activos[:6]]
            if len(activos) > 6:
                lineas.append(f"+ {len(activos) - 6} skill(s) más…")
            self.skills_resumen_ui.config(text="\n".join(lineas) if lineas else "Sin skills activos.")

    def limite_elegido(self):
        val = str(self.limite.get()).strip()
        if val.isdigit():
            return max(1, int(val))
        return 0

    def skills_ui(self):
        self.skills_vista = bloque(self.cuerpo, FONDO)
        bar = bloque(self.skills_vista, FONDO)
        bar.pack(fill="x", pady=(0, px(16)))
        etiqueta(bar, "Skills del agente", 22, LETRA, True).pack(side="left")
        self.skills_cuenta = etiqueta(bar, "", 13, SUAVE)
        self.skills_cuenta.pack(side="left", padx=px(14))
        boton(bar, "+ Nuevo Skill", lambda: EditorSkill(self), True, 13, 12, 7).pack(side="right")
        boton(bar, "Recargar", self.recargar_skills, tam=13, padx=11, pady=7).pack(side="right", padx=(0, px(8)))
        boton(bar, "📄 Plantilla .MD", self.nueva_skill_plantilla, tam=13, padx=11, pady=7).pack(side="right", padx=(0, px(8)))
        boton(bar, "🧠 Auto-crear con Colab", self.autocreate_skill_colab, tam=13, padx=11, pady=7).pack(side="right", padx=(0, px(8)))

        izq = bloque(self.skills_vista, borde=True)
        izq.pack(side="left", fill="both", expand=True, padx=(0, px(16)))
        acc = bloque(izq)
        acc.pack(side="bottom", fill="x", padx=px(11), pady=px(8))
        self.skills_acciones = []
        for nom, fn in [("Editar", self.editar_skill), ("Activar / Desactivar", self.alternar_skill),
                        ("Duplicar", self.duplicar_skill), ("Quitar", self.quitar_skill)]:
            b = boton(acc, nom, fn, tam=13, padx=11, pady=6)
            b.pack(side="left", padx=px(3))
            self.skills_acciones.append(b)
        bloque(izq, LINEA, height=1).pack(side="bottom", fill="x")

        cont = bloque(izq)
        cont.pack(fill="both", expand=True)
        sc = ttk.Scrollbar(cont, orient="vertical")
        self.skills_canvas = tk.Canvas(cont, bg=PANEL, highlightthickness=0, yscrollcommand=sc.set)
        sc.configure(command=self.skills_canvas.yview)
        sc.pack(side="right", fill="y")
        self.skills_canvas.pack(fill="both", expand=True)
        self.skills_filas = bloque(self.skills_canvas)
        self.skills_vent = self.skills_canvas.create_window(0, 0, anchor="nw", window=self.skills_filas)
        self.skills_canvas.bind("<Configure>", lambda e: self.skills_canvas.itemconfigure(self.skills_vent, width=e.width))
        self.skills_filas.bind("<Configure>", lambda _: self.skills_canvas.configure(scrollregion=self.skills_canvas.bbox("all")))

        der = bloque(self.skills_vista, borde=True, width=px(430))
        der.pack(side="right", fill="y")
        der.pack_propagate(False)
        d = bloque(der)
        d.pack(fill="both", expand=True, padx=px(20), pady=px(18))
        self.sk_titulo = etiqueta(d, "", 18, LETRA, True, wraplength=px(385), justify="left", anchor="w")
        self.sk_titulo.pack(fill="x")
        self.sk_estado = etiqueta(d, "", 13, MENTA, True, anchor="w")
        self.sk_estado.pack(fill="x", pady=(px(4), px(8)))
        self.sk_desc = etiqueta(d, "", 13, SUAVE, wraplength=px(385), justify="left", anchor="w")
        self.sk_desc.pack(fill="x", pady=(0, px(8)))
        self.sk_claves = etiqueta(d, "", 12, AZUL, wraplength=px(385), justify="left", anchor="w")
        self.sk_claves.pack(fill="x", pady=(0, px(10)))
        bloque(d, LINEA, height=1).pack(fill="x", pady=(0, px(10)))
        self.sk_texto = tk.Text(d, bg=FONDO, fg=LETRA, font=fuente(13), relief="flat", wrap="word",
                                padx=px(10), pady=px(8), state="disabled", highlightthickness=1,
                                highlightbackground=LINEA)
        self.sk_texto.pack(fill="both", expand=True)
        boton(d, "Editar este Skill", self.editar_skill, False, 13, 12, 7).pack(fill="x", pady=(px(10), 0))

    def recargar_skills(self, seleccionar_slug=None):
        self.skills = sk.cargar_todos()
        if seleccionar_slug:
            for i, s in enumerate(self.skills):
                if s.slug == seleccionar_slug:
                    self.skill_indice = i
                    break
        self.refrescar_skills_ui()
        self.actualizar_progreso_ui()

    def refrescar_skills_ui(self):
        if not hasattr(self, "skills_filas"):
            return
        for child in self.skills_filas.winfo_children():
            child.destroy()
        self.skills_rows = []
        activos = sum(s.activo for s in self.skills)
        self.skills_cuenta.config(text=f"{activos} de {len(self.skills)} activos · skills/*.md")
        for i, s in enumerate(self.skills):
            fila = bloque(self.skills_filas, height=px(44), cursor="hand2")
            fila.pack(fill="x")
            fila.pack_propagate(False)
            bloque(fila, PANEL, width=px(3)).pack(side="left", fill="y")
            etiqueta(fila, "●" if s.activo else "○", 14, MENTA if s.activo else SUAVE, True).pack(
                side="left", padx=(px(14), px(10)))
            estado_txt = f"Rutina: {s.rutina}" if s.rutina else ("Activo" if s.activo else "Inactivo")
            etiqueta(fila, estado_txt, 12, AZUL if s.rutina else (MENTA if s.activo else SUAVE)).pack(
                side="right", padx=px(14))
            etiqueta(fila, s.nombre, 14, LETRA if s.activo else SUAVE, True, anchor="w").pack(
                side="left", fill="x", expand=True)
            for w in [fila, *fila.winfo_children()]:
                w.bind("<Button-1>", lambda _, j=i: self.seleccionar_skill(j))
                w.bind("<Double-Button-1>", lambda _: self.editar_skill())
                w.bind("<Button-3>", lambda e, j=i: self.menu_skill(e, j))
            self.skills_rows.append(fila)
        if self.skills:
            self.seleccionar_skill(min(self.skill_indice, len(self.skills) - 1))
        else:
            for b in self.skills_acciones:
                b.config(state="disabled")

    def seleccionar_skill(self, idx):
        self.skill_indice = idx
        for b in self.skills_acciones:
            b.config(state="normal")
        for j, fila in enumerate(self.skills_rows):
            color = SELEC if j == idx else PANEL
            fila.config(bg=color)
            for k, w in enumerate(fila.winfo_children()):
                w.config(bg=MENTA if k == 0 and j == idx else color)
        s = self.skills[idx]
        self.sk_titulo.config(text=s.nombre)
        est = "●  Activo" if s.activo else "○  Desactivado"
        if s.rutina:
            est += f"  ·  Vinculado a «{s.rutina}»"
        self.sk_estado.config(text=est, fg=MENTA if s.activo else ORO)
        self.sk_desc.config(text=s.descripcion or "Sin descripción.")
        self.sk_claves.config(text="Palabras clave: " + (", ".join(s.palabras_clave) or "(ninguna)"))
        self.sk_texto.config(state="normal")
        self.sk_texto.delete("1.0", "end")
        self.sk_texto.insert("1.0", s.instrucciones)
        self.sk_texto.config(state="disabled")

    def menu_skill(self, event, idx):
        self.seleccionar_skill(idx)
        s = self.skills[idx]
        m = menu_contextual(self.root)
        m.add_command(label="Editar skill", command=self.editar_skill)
        m.add_command(label="Desactivar" if s.activo else "Activar", command=self.alternar_skill)
        m.add_command(label="Duplicar skill", command=self.duplicar_skill)
        m.add_separator()
        m.add_command(label="Quitar skill", command=self.quitar_skill)
        abrir_menu(m, event.x_root, event.y_root)

    def editar_skill(self):
        if self.skills:
            EditorSkill(self, self.skills[self.skill_indice])

    def nueva_skill_plantilla(self):
        borrador = sk.Skill(
            slug="mi-skill-personal",
            nombre="Mi nuevo Skill",
            descripcion="Describe en una frase qué resuelve este flujo.",
            palabras_clave=["palabra1", "palabra2"],
            instrucciones=sk.plantilla_base_texto(),
            activo=True,
            rutina="",
            archivo=None,
        )
        EditorSkill(self, borrador)
        self.estado("Plantilla cargada · Guía completa en PLANTILLA_SKILL.md.")

    def autocreate_skill_colab(self):
        if self.generando_skill:
            return self.estado("Ya se está generando un Skill en Colab…", ORO)
        if not self.servidor or not self.servidor.vision:
            self.conectar()
            return self.informar(
                "Conecta Colab primero",
                "Comprueba la conexión con tu modelo visual en la pestaña Agente IA antes de auto-crear un Skill.",
            )

        def iniciar_generacion(pista):
            self.generando_skill = True
            self.estado("Colab está analizando tus flujos e imágenes para redactar un Skill…", MENTA)
            modelo_elegido = self.modelo_colab.get().strip() or self.servidor.modelo
            rutinas_snap = self.rutinas_para_ia()

            def tarea():
                try:
                    borrador = autodidacta.generar_skill_autodidacta(modelo_elegido, rutinas_snap, pista)
                    self.eventos.put(("skill_generado", borrador))
                except Exception as exc:
                    self.eventos.put(("skill_generado", exc))

            threading.Thread(target=tarea, daemon=True).start()

        self.informar(
            "Auto-crear Skill con Colab",
            "Colab analizará el mosaico visual de tus flujos y plantillas (sin atajos) para redactar un borrador editable en skills/*.md.\n\nEscribe una indicación breve o deja el texto sugerido:",
            iniciar_generacion,
            "Generar con Colab",
            inicial="Analizar mis flujos e imágenes actuales",
        )

    def alternar_skill(self):
        if not self.skills:
            return
        s = self.skills[self.skill_indice]
        s.activo = not s.activo
        try:
            sk.guardar_skill(s)
        except (ValueError, OSError) as exc:
            return self.informar("No se pudo actualizar el skill", str(exc))
        self.recargar_skills(s.slug)
        self.estado(f"Skill «{s.nombre}» {'activado' if s.activo else 'desactivado'}.")

    def duplicar_skill(self):
        if not self.skills:
            return
        orig = self.skills[self.skill_indice]
        copia = sk.Skill(
            slug=sk.slug_seguro(orig.slug + "-copia"),
            nombre=orig.nombre + " (copia)",
            descripcion=orig.descripcion,
            palabras_clave=list(orig.palabras_clave),
            instrucciones=orig.instrucciones,
            activo=orig.activo,
            rutina=orig.rutina,
        )
        n = 2
        ocupados = {s.slug for s in self.skills}
        while copia.slug in ocupados:
            copia.slug = sk.slug_seguro(f"{orig.slug}-copia-{n}")
            n += 1
        try:
            guardado = sk.guardar_skill(copia)
        except (ValueError, OSError) as exc:
            return self.informar("No se pudo duplicar", str(exc))
        self.recargar_skills(guardado.slug)
        self.estado(f"Skill duplicado como «{guardado.nombre}».")

    def quitar_skill(self):
        if not self.skills:
            return
        s = self.skills[self.skill_indice]

        def confirmar():
            try:
                sk.eliminar_skill(s)
            except (ValueError, OSError) as exc:
                return self.informar("No se pudo quitar el skill", str(exc))
            self.recargar_skills()
            self.estado(f"Skill «{s.nombre}» eliminado.")

        self.informar("Quitar Skill", f"¿Eliminar el skill «{s.nombre}» de skills/?", confirmar, "Quitar")

    def prompt_ui(self):
        self.prompt_vista = bloque(self.cuerpo, FONDO)
        bar = bloque(self.prompt_vista, FONDO)
        bar.pack(fill="x", pady=(0, px(8)))
        etiqueta(bar, "Prompt Maestro y Herramientas IA", 20, LETRA, True).pack(side="left")
        boton(bar, "💾  Guardar cambios", self.guardar_prompt_ui, True, 12, padx=12, pady=5).pack(side="right")
        boton(bar, "↺  Restaurar original", self.restaurar_prompt_ui, tam=12, padx=10, pady=5).pack(
            side="right", padx=(0, px(8)))
        boton(bar, "Flujos visibles IA", self.abrir_gestor_rutinas, tam=12, padx=10, pady=5).pack(
            side="right", padx=(0, px(8)))

        izq = bloque(self.prompt_vista, borde=True)
        izq.pack(side="left", fill="both", expand=True, padx=(0, px(15)))
        a = bloque(izq)
        a.pack(fill="both", expand=True, padx=px(16), pady=px(10))

        cab_pm = bloque(a)
        cab_pm.pack(fill="x")
        etiqueta(cab_pm, "Prompt Maestro del Agente", 15, LETRA, True).pack(side="left")
        etiqueta(cab_pm, "Instrucción base enviada a Qwen/Colab", 11, SUAVE).pack(side="right")

        marco_pm = bloque(a, FONDO, borde=True)
        marco_pm.pack(fill="both", expand=True, pady=(px(4), px(7)))
        sc_pm = ttk.Scrollbar(marco_pm, orient="vertical")
        self.txt_prompt_maestro = tk.Text(
            marco_pm, height=9, bg=FONDO, fg=LETRA, padx=px(10), pady=px(7),
            wrap="word", insertbackground=MENTA, font=fuente(12), relief="flat",
            yscrollcommand=sc_pm.set,
        )
        sc_pm.config(command=self.txt_prompt_maestro.yview)
        sc_pm.pack(side="right", fill="y")
        self.txt_prompt_maestro.pack(side="left", fill="both", expand=True)
        self.txt_prompt_maestro.insert("1.0", self.cfg_agente["prompt_maestro"])

        etiqueta(a, "Reglas o instrucciones extra fijas (se suman en cada sesión)", 13, LETRA, True).pack(anchor="w")
        etiqueta(a, "Ej.: Prioriza los flujos con más pasos, nombra todo en MAYÚSCULAS o verifica siempre cada PDF.",
                 11, SUAVE).pack(anchor="w", pady=(px(1), px(3)))
        self.txt_instrucciones_extra = tk.Text(
            a, height=3, bg=FONDO, fg=LETRA, padx=px(10), pady=px(6),
            wrap="word", insertbackground=MENTA, font=fuente(12), relief="flat",
            highlightthickness=1, highlightbackground=LINEA, highlightcolor=MENTA,
        )
        self.txt_instrucciones_extra.pack(fill="x")
        if self.cfg_agente["instrucciones_extra"]:
            self.txt_instrucciones_extra.insert("1.0", self.cfg_agente["instrucciones_extra"])

        der = bloque(self.prompt_vista, borde=True, width=px(385))
        der.pack(side="right", fill="y")
        der.pack_propagate(False)
        b = bloque(der)
        b.pack(fill="both", expand=True, padx=px(16), pady=px(10))

        etiqueta(b, "Visión y Herramientas", 15, LETRA, True).pack(anchor="w")
        fila_cfg = bloque(b)
        fila_cfg.pack(fill="x", pady=(px(5), px(6)))
        etiqueta(fila_cfg, "Nitidez", 12, SUAVE, True).pack(side="left", padx=(0, px(5)))
        cb_cal = ttk.Combobox(
            fila_cfg, state="readonly", textvariable=self.calidad_ia,
            values=("rapida", "equilibrada", "alta"), font=fuente(11), width=11,
        )
        cb_cal.pack(side="left")
        cb_cal.bind("<<ComboboxSelected>>", lambda _: self.guardar_prompt_ui(silencioso=True))
        cb_tmp = ttk.Combobox(
            fila_cfg, state="readonly", textvariable=self.temperatura_ia,
            values=("0.1", "0.2", "0.4", "0.6", "0.8"), font=fuente(11), width=5,
        )
        cb_tmp.pack(side="right")
        cb_tmp.bind("<<ComboboxSelected>>", lambda _: self.guardar_prompt_ui(silencioso=True))
        etiqueta(fila_cfg, "Temp.", 12, SUAVE, True).pack(side="right", padx=(0, px(5)))

        opciones_herr = (
            ("nutrir_flujos_por_titulo", "Nutrir IA con flujos por Título y riqueza"),
            ("enviar_mosaico_visual", "Enviar mosaico visual de controles (turno 1)"),
            ("radar_opencv", "Radar OpenCV activo sobre cada captura"),
            ("captura_pagina", "Captura limpia de página web con scroll"),
            ("carpetas_y_archivos", "Crear subcarpetas y guardar en Windows"),
            ("retorno_pestanas", "Cerrar pestaña PDF extra y volver al portal"),
            ("ejecutar_rutinas_locales", "Permitir ejecutar rutinas grabadas"),
        )
        for clave_h, etiqueta_h in opciones_herr:
            chk = check(b, etiqueta_h, self.herramientas_ia[clave_h])
            chk.config(font=fuente(12), pady=0,
                       command=lambda: self.guardar_prompt_ui(silencioso=True))
            chk.pack(fill="x", pady=0)

        cab_rk = bloque(b)
        cab_rk.pack(fill="x", pady=(px(7), px(3)))
        etiqueta(cab_rk, "Flujos enviados a la IA (Título + Riqueza)", 12, LETRA, True).pack(side="left")
        boton(cab_rk, "↻", self.refrescar_ranking_flujos_ui, tam=11, padx=7, pady=1).pack(side="right")

        self.txt_ranking_flujos = tk.Text(
            b, height=5, bg=FONDO, fg=SUAVE, padx=px(8), pady=px(5),
            wrap="word", font=fuente(11), relief="flat", state="disabled",
            highlightthickness=1, highlightbackground=LINEA,
        )
        self.txt_ranking_flujos.pack(fill="both", expand=True)

    def guardar_prompt_ui(self, silencioso=False):
        pm = self.txt_prompt_maestro.get("1.0", "end").strip()
        extra = self.txt_instrucciones_extra.get("1.0", "end").strip()
        try:
            temp = float(self.temperatura_ia.get())
        except ValueError:
            temp = 0.2
        nuevo = {
            "prompt_maestro": pm or agente.REGLAS_AGENTE,
            "instrucciones_extra": extra,
            "calidad_imagen": self.calidad_ia.get(),
            "temperatura": temp,
            "herramientas": {k: bool(v.get()) for k, v in self.herramientas_ia.items()},
        }
        try:
            self.cfg_agente = agente.guardar_config_agente(nuevo)
        except OSError as exc:
            if not silencioso:
                self.informar("No se pudo guardar", str(exc)[:300])
            return
        self.refrescar_ranking_flujos_ui()
        if not silencioso:
            self.estado("Prompt Maestro y herramientas guardados · Listos para el Agente IA.")

    def restaurar_prompt_ui(self):
        def confirmar():
            try:
                self.cfg_agente = agente.restaurar_config_agente()
            except OSError as exc:
                return self.informar("No se pudo restaurar", str(exc)[:300])
            self.txt_prompt_maestro.delete("1.0", "end")
            self.txt_prompt_maestro.insert("1.0", self.cfg_agente["prompt_maestro"])
            self.txt_instrucciones_extra.delete("1.0", "end")
            self.calidad_ia.set(self.cfg_agente["calidad_imagen"])
            self.temperatura_ia.set(f"{self.cfg_agente['temperatura']:g}")
            for k, var in self.herramientas_ia.items():
                var.set(bool(self.cfg_agente["herramientas"].get(k, True)))
            self.refrescar_ranking_flujos_ui()
            self.estado("Prompt Maestro y herramientas restaurados a los valores originales.")

        self.informar(
            "Restaurar Prompt Maestro",
            "¿Volver al Prompt Maestro original y reactivar todas las herramientas por defecto?",
            confirmar,
            "Restaurar",
        )

    def refrescar_ranking_flujos_ui(self):
        if not hasattr(self, "txt_ranking_flujos"):
            return
        meta_actual = self.meta.get("1.0", "end").strip() if hasattr(self, "meta") else ""
        visibles = self.rutinas_para_ia()
        ranking = autodidacta.puntuar_flujos_para_meta(visibles, meta_actual)
        if not self.herramientas_ia["nutrir_flujos_por_titulo"].get():
            lineas = ["Nutrición de flujos desactivada en las casillas de arriba."]
        elif not ranking:
            lineas = ["No hay rutinas marcadas como visibles para la IA. Pulsa «Flujos visibles IA»."]
        else:
            lineas = []
            for pos, info in enumerate(ranking[:15], 1):
                tag = f"★ match título +{info['score_titulo']}" if info["score_titulo"] else f"riqueza {info['riqueza']}"
                lineas.append(
                    f"{pos}. {info['titulo']} · {info['total_pasos']} pasos "
                    f"({info['pasos_visuales']} img) · {tag}"
                )
        self.txt_ranking_flujos.config(state="normal")
        self.txt_ranking_flujos.delete("1.0", "end")
        self.txt_ranking_flujos.insert("1.0", "\n".join(lineas))
        self.txt_ranking_flujos.config(state="disabled")

    def conectar(self):
        if self.conectando:
            return
        try:
            asistente.configurar(
                base_url=self.url_colab.get().strip(),
                modelo=self.modelo_colab.get().strip() or None,
            )
        except ValueError as exc:
            self.conexion_ui.config(text="URL inválida", fg=ORO)
            self.info_ia.config(text=str(exc))
            return
        self.conectando = True
        self.servidor = None
        self.conexion_ui.config(text="Comprobando…", fg=SUAVE)
        self.info_ia.config(text="Solo se consultan los datos del servidor.")
        preferido = self.modelo_colab.get().strip() or None
        def comprobar():
            try:
                res = asistente.estado(preferido=preferido)
            except Exception as e:
                res = str(e)
            self.eventos.put(("conexion", res))
        threading.Thread(target=comprobar, daemon=True).start()

    def pedir(self):
        self.guardar_prompt_ui(silencioso=True)
        meta = self.meta.get("1.0", "end").strip()
        if not 1 <= len(meta) <= 1200:
            return self.estado("Escribe un objetivo de hasta 1200 caracteres.", ORO)
        destino = self.destino_agente.get().strip()
        # Regla sin atajos: si el usuario autorizó Colab, siempre se ejecuta el agente multimodal en Colab.
        if not self.consentir.get():
            try:
                conocida = recordar(meta, self.rutinas_para_ia())
            except ValueError as exc:
                return self.estado(str(exc), ORO)
            if conocida is not None:
                if any(p.tipo != "clic" for p in conocida.pasos):
                    return self.estado("La rutina cambió de acciones. Iníciala desde Rutinas.", ORO)
                lim = self.limite_elegido() or self.progreso.limite_actual
                self.iniciar("memoria", rutina=conocida, aprender=self.aprender_ia.get(), hasta=lim)
                return
            try:
                directo = agente.intentar_skill_directo(meta, destino)
            except (ValueError, OSError) as exc:
                return self.informar("Skill local", str(exc))
            if directo:
                self.actualizar_progreso_ui()
                self.estado(directo[:120])
                return self.informar("Skill completado localmente", directo)
            return self.estado("Autoriza el envío de capturas a Colab para iniciar el agente.", ORO)
        if not self.servidor or not self.servidor.vision:
            self.conectar()
            return self.estado("Comprueba que el modelo tenga visión y vuelve a iniciar.", ORO)
        modelo_activo = self.modelo_colab.get().strip() or self.servidor.modelo
        self.iniciar(
            "agente",
            meta=meta,
            modelo=modelo_activo,
            limite=self.limite_elegido(),
            aprender=self.aprender_ia.get(),
            automatico=self.agente_auto.get(),
            auto_aumentar=self.agente_progresivo.get(),
            destino=destino,
            nombres_archivos=self.nombres_agente.get().strip(),
            rutinas_disponibles=self.rutinas_para_ia(),
            skills_activos=list(self.skills),
            autodidacta_activo=self.agente_autodidacta.get(),
            escritorio=self.agente_escritorio.get(),
            propia_hwnd=self.hwnd_propio(),
        )

    def grabar_clics(self):
        self.iniciar("grabar", escritorio=self.escritorio.get(), propia_hwnd=self.hwnd_propio())

    def lanzar(self):
        desde = self.indice if self.desde.get() else 0
        dato = self.ruc.get().strip()
        if any(p.tipo == "ruc" for p in self.rutina.pasos[desde:]):
            if not (dato.isascii() and dato.isdigit() and len(dato) == 13):
                return self.estado("Introduce los 13 dígitos del RUC para iniciar.", ORO)
        self.iniciar("rutina", rutina=self.rutina, automatico=self.auto.get(), ruc=dato, desde=desde,
                     aprender=True, escritorio=self.escritorio.get(), propia_hwnd=self.hwnd_propio())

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
            texto = ("Prepara tus ventanas y pulsa F8. Espera a ver «Grabando» antes de hacer clic "
                     "(incluye diálogos y ventanas fuera del navegador). F9 guarda y F10 descarta."
                     if opciones.get("escritorio") else
                     "Activa la ventana y pulsa F8. Espera a ver «Grabando» antes de hacer clic. "
                     "F9 guarda y F10 descarta.")
            return self.informar(
                "Grabar una rutina",
                texto + "\n\nLos recortes se guardan en datos. Evita campos privados.",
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
            self.estado("Grabación guardada. Ponle un título claro para que la IA sepa cuándo usar este flujo.")
            if modo == "grabar":
                def guardar_titulo(nombre):
                    r = self.borrador()
                    r.nombre = nombre
                    if not r.objetivo.strip():
                        r.objetivo = nombre
                    self.guardar_cambio(r, self.indice)
                    self.refrescar_ranking_flujos_ui()
                    self.estado(f"Flujo «{r.nombre}» ({len(r.pasos)} pasos) listo para nutrir a la IA.")

                self.informar(
                    "Título del flujo grabado",
                    "Ponle un título descriptivo (ej. «Fase 3 Accionistas» o «Guardar PDF portal») "
                    "para que la IA sepa cuándo usar este flujo:",
                    guardar_titulo,
                    "Guardar título",
                    inicial=res.nombre,
                )
        elif isinstance(res, Exception):
            if modo == "rutina" and indice is not None:
                self.mostrar_fila(indice)
                self.desde.set(True)
            if modo in ("ia", "agente"):
                self.conectar()
            self.estado("Se detuvo la sesión. Revisa el último paso.", ORO)
            self.informar("Sesión detenida", str(res)[:320])
        else:
            if modo == "agente":
                self.recargar_skills()
                self.actualizar_progreso_ui()
            self.estado("Aprendido y guardado en Rutinas." if aprendida else str(res))
            if modo in ("ia", "agente") and len(str(res)) > 60:
                self.informar("Agente visual" if modo == "agente" else "Asistente visual", str(res)[:360])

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
                if evento == "archivos":
                    self.recibir_archivos(valor)
                if evento == "aviso" and self.aviso:
                    self.aviso.mostrar(*valor)
                if evento == "aviso" and self.demo:
                    self.aviso_practica(*valor)
                if evento == "final":
                    if self.cerrando:
                        self.soltar.cerrar()
                        self.root.destroy()
                        return
                    self.terminar(*valor)
                if evento == "conexion":
                    self.conectando = False
                    if isinstance(valor, asistente.Servidor):
                        self.servidor = valor
                        self.conexion_ui.config(text="●   Visión disponible" if valor.vision else "Sin visión",
                                                fg=MENTA if valor.vision else ORO)
                        archivo_txt = f"\n{valor.archivo}" if valor.archivo else ""
                        self.info_ia.config(text=f"{valor.modelo}{archivo_txt}\n{asistente.BASE_URL}  ·  {valor.contexto:,} tokens")
                        if hasattr(self, "combo_modelo"):
                            self.combo_modelo["values"] = valor.modelos or (valor.modelo,)
                            self.modelo_colab.set(valor.modelo)
                    else:
                        self.conexion_ui.config(text="Sin conexión", fg=ORO)
                        self.info_ia.config(text=valor[:145])
                if evento == "skill_generado":
                    self.generando_skill = False
                    if isinstance(valor, sk.Skill):
                        self.estado(f"Borrador «{valor.nombre}» generado por Colab. Revísalo y guárdalo.")
                        EditorSkill(self, valor)
                    else:
                        self.estado("No se pudo generar el Skill en Colab.", ORO)
                        self.informar("Auto-crear Skill", str(valor)[:320])
        except Empty:
            pass
        self._tick = self.root.after(45, self.actualizar)

    def iniciar_confirmar(self):
        if not self.sesion:
            return
        if self.sesion.teclas.pausa.is_set():
            self.sesion.teclas.pausa.clear()
        self.sesion.teclas.aceptar.set()

    def pausar_reanudar(self):
        if not self.sesion:
            return
        if self.sesion.teclas.modo_pausa:
            if self.sesion.teclas.pausa.is_set():
                self.sesion.teclas.pausa.clear()
                self.sesion.teclas.aceptar.set()
            else:
                self.sesion.teclas.pausa.set()
        else:
            self.cancelar()

    def cancelar(self):
        if self.sesion:
            self.sesion.teclas.pausa.clear()
            self.sesion.teclas.fin.set()

    def cerrar(self):
        if not self.sesion:
            self.soltar.cerrar()
            self.root.destroy()
        elif not self.cerrando:
            self.cerrando = True
            self.cancelar()
            # Dar margen para soltar los atajos y restaurar el portapapeles.
            self.root.after(1500, lambda: (self.soltar.cerrar(), self.root.destroy()))
