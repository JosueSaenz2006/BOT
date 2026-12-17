"""Navegación interna sin ventanas secundarias ni bucles de eventos anidados."""
import tkinter as tk
from tkinter import ttk

import cv2 as cv

from rutinas import BASE, RECURSOS, leer_png
from estilo import (FONDO, PANEL, LINEA, ALTO, LETRA, SUAVE, MENTA, ORO, ROJO,
                    bloque, boton, campo, etiqueta, foto, fuente, px)


class Navegacion:
    def preparar_vistas(self):
        self.principal = bloque(self.root, FONDO)
        self.principal.pack(fill="both", expand=True)
        self.vistas = [(self.principal, None)]
        self.root.bind("<Escape>", self._escape)
        self.root.bind("<Control-Return>", self._aceptar)

    def _escape(self, _):
        if self.sesion:
            self.cancelar()
        else:
            self.volver()
        return "break"

    def _aceptar(self, _):
        accion = self.vistas[-1][1]
        if accion and not self.sesion:
            accion()
        return "break"

    def abrir_vista(self, aceptar=None):
        self.vistas[-1][0].pack_forget()
        pagina = bloque(self.root, FONDO)
        self.vistas.append((pagina, aceptar))
        pagina.pack(fill="both", expand=True)
        pagina.focus_set()
        return pagina

    def volver(self):
        if len(self.vistas) > 1:
            pagina, _ = self.vistas.pop()
            pagina.destroy()
            anterior = self.vistas[-1][0]
            anterior.pack(fill="both", expand=True)
            anterior.focus_set()

    def tarjeta(self, ancho, alto, aceptar=None):
        pagina = self.abrir_vista(aceptar)
        tarjeta = bloque(pagina, PANEL, borde=True)
        tarjeta.place(relx=.5, rely=.5, anchor="center", width=px(ancho), height=px(alto))
        return tarjeta

    def informar(self, titulo, mensaje, accion=None, aceptar="Continuar", inicial=None):
        """Los mensajes también son páginas. Se conserva el borrador que hay debajo."""
        def confirmar():
            valor = entrada.get().strip() if entrada is not None else None
            if valor == "":
                entrada.focus_set()
                return
            self.volver()
            if accion:
                accion() if valor is None else accion(valor)

        vista = self.tarjeta(640, 336, confirmar)
        cuerpo = bloque(vista)
        cuerpo.pack(fill="both", expand=True, padx=px(28), pady=px(25))
        etiqueta(cuerpo, "VISION BOT", 13, MENTA, True).pack(anchor="w")
        etiqueta(cuerpo, titulo, 22, LETRA, True).pack(anchor="w", pady=(px(6), px(14)))
        pie = bloque(cuerpo)
        pie.pack(side="bottom", fill="x", pady=(px(14), 0))
        boton(pie, aceptar if accion else "Volver", confirmar, True).pack(side="right")
        if accion:
            boton(pie, "Cancelar", self.volver).pack(side="right", padx=px(10))
        etiqueta(cuerpo, mensaje, 15, SUAVE, wraplength=px(578), justify="left").pack(anchor="w")
        entrada = None
        if inicial is not None:
            valor = tk.StringVar(value=inicial)
            entrada = campo(cuerpo, valor)
            entrada.valor = valor
            entrada.pack(fill="x", pady=px(12))
            entrada.focus_set()
            entrada.selection_range(0, "end")
            entrada.bind("<Return>", lambda _: confirmar())

    def gestionar_rutina(self):
        vista = self.tarjeta(660, 470)
        area = bloque(vista)
        area.pack(fill="both", expand=True, padx=px(28), pady=px(24))
        cab = bloque(area)
        cab.pack(fill="x")
        etiqueta(cab, "Gestionar rutina", 22, LETRA, True).pack(side="left")
        boton(cab, "←  Volver", self.volver, tam=13, pady=6).pack(side="right")
        etiqueta(area, self.rutina.nombre, 15, MENTA, anchor="w").pack(fill="x", pady=(px(8), px(20)))

        def elegir(fn):
            self.volver()
            fn()

        opciones = [("Renombrar", lambda: self.renombrar(False)),
                    ("Guardar una copia", lambda: self.renombrar(True)),
                    ("Editar JSON", self.editar_json)]
        if self.rutina.archivo:
            opciones.extend([("Recargar desde JSON", self.recargar), ("Archivar rutina", self.archivar)])
        for nombre, fn in opciones:
            b = boton(area, nombre, lambda f=fn: elegir(f), anchor="w")
            if nombre == "Archivar rutina":
                b.config(fg=ROJO, activeforeground=ROJO)
            b.pack(fill="x", pady=px(4))
        etiqueta(area, "El ejemplo original se conserva al guardar cambios.", 13, SUAVE).pack(
            side="bottom", anchor="w")

    def elegir_png(self, recibir, varios=False):
        return SelectorPNG(self, recibir, varios)


class SelectorPNG:
    """Selector interno limitado a las carpetas del proyecto."""
    def __init__(self, panel, recibir, varios):
        self.panel = panel
        self.recibir = recibir
        self.varios = varios
        vista = panel.tarjeta(855, 545, self.aceptar)
        area = bloque(vista)
        area.pack(fill="both", expand=True, padx=px(24), pady=px(20))
        etiqueta(area, "Añadir imágenes" if varios else "Elegir un botón", 22, LETRA, True).pack(anchor="w")
        barra = bloque(area)
        barra.pack(fill="x", pady=px(14))
        self.arriba = boton(barra, "↑  Subir", self.subir, tam=13, pady=6)
        self.arriba.pack(side="left")
        boton(barra, "Plantillas", lambda: self.abrir(RECURSOS), tam=13, pady=6).pack(side="left", padx=px(8))
        self.ruta = etiqueta(barra, "", 14, MENTA, anchor="w")
        self.ruta.pack(side="left", fill="x", expand=True)
        pie = bloque(area)
        pie.pack(fill="x", side="bottom", pady=(px(14), 0))
        boton(pie, "Añadir" if varios else "Elegir", self.aceptar, True).pack(side="right")
        boton(pie, "Volver", panel.volver).pack(side="right", padx=px(8))
        leyenda = "Usa Ctrl o Mayús para seleccionar varios PNG." if varios else "Elige un PNG de hasta 500 × 300 px."
        etiqueta(pie, leyenda, 13, SUAVE).pack(side="left")
        izq = bloque(area)
        izq.pack(side="left", fill="both", expand=True, padx=(0, px(15)))
        self.lista = tk.Listbox(izq, bg=FONDO, fg=LETRA, font=fuente(15), highlightthickness=1,
                                highlightbackground=LINEA, highlightcolor=MENTA, width=28, bd=0,
                                selectbackground=ALTO, selectforeground=MENTA, exportselection=False,
                                selectmode="extended" if varios else "browse", activestyle="none")
        scroll = ttk.Scrollbar(izq, command=self.lista.yview)
        scroll.pack(side="right", fill="y")
        self.lista.config(yscrollcommand=scroll.set)
        self.lista.pack(fill="both", expand=True)
        self.lista.bind("<<ListboxSelect>>", self.preview)
        self.lista.bind("<Double-Button-1>", self.aceptar)
        self.lista.bind("<Return>", self.aceptar)
        self.lista.bind("<BackSpace>", lambda _: self.subir())
        der = bloque(area, FONDO, width=px(385))
        der.pack(side="right", fill="y")
        der.pack_propagate(False)
        self.nota = etiqueta(der, "", 14, SUAVE, wraplength=px(355), justify="left")
        self.nota.pack(side="bottom", pady=px(18))
        self.imagen = etiqueta(der, "", 15, SUAVE)
        self.imagen.pack(expand=True)
        self.abrir(RECURSOS)

    def abrir(self, carpeta):
        try:
            if carpeta.resolve() != carpeta or not carpeta.is_relative_to(BASE):
                raise ValueError("Elige una carpeta dentro de VISION-bot.")
            entradas = [p for p in carpeta.iterdir() if not p.name.startswith(".")
                        and not p.is_symlink() and not p.is_junction() and p.name != "__pycache__"
                        and (p.is_dir() or p.suffix.lower() == ".png")]
            self.archivos = sorted(entradas, key=lambda p: (not p.is_dir(), p.name.casefold()))
        except (ValueError, OSError) as e:
            return self.nota.config(text=str(e), fg=ORO)
        self.carpeta = carpeta
        self.ruta.config(text=str(carpeta.relative_to(BASE.parent)))
        self.arriba.config(state="disabled" if carpeta == BASE else "normal")
        self.lista.delete(0, "end")
        for p in self.archivos:
            self.lista.insert("end", "  " + (p.name + "   /" if p.is_dir() else p.name))
        self.lista.focus_set()
        self.preview()

    def subir(self):
        if self.carpeta != BASE:
            self.abrir(self.carpeta.parent)

    def seleccion(self):
        return [self.archivos[i] for i in self.lista.curselection()]

    def preview(self, *_):
        self.imagen.config(image="", text="")
        self.imagen.foto = None
        seleccion = self.seleccion()
        if not seleccion:
            return self.nota.config(text="Selecciona un archivo o abre una carpeta con doble clic.", fg=SUAVE)
        archivo = seleccion[0]
        if archivo.is_dir():
            return self.nota.config(text="Doble clic para abrir la carpeta.", fg=MENTA)
        try:
            img = leer_png(archivo)
        except (OSError, ValueError, cv.error) as e:
            return self.nota.config(text=str(e), fg=ORO)
        h, w = img.shape[:2]
        self.imagen.foto = foto(img, min(3, px(345)/w, px(190)/h))
        self.imagen.config(image=self.imagen.foto)
        self.nota.config(text=f"{archivo.name}  ·  {w} × {h} px\nSelección actual  ·  {len(seleccion)}", fg=SUAVE)

    def aceptar(self, *_):
        seleccion = self.seleccion()
        if not seleccion:
            return
        if len(seleccion) == 1 and seleccion[0].is_dir():
            self.abrir(seleccion[0])
            return
        if any(p.is_dir() for p in seleccion):
            return self.nota.config(text="Selecciona solo imágenes.", fg=ORO)
        self.panel.volver()
        self.recibir(seleccion if self.varios else seleccion[0])
