"""Navegación interna sin ventanas secundarias ni bucles de eventos anidados."""
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

import cv2 as cv

import recortes
from rutinas import (BASE, RECURSOS, MAX_BYTES, MAX_LADO, Rutina, leer_png,
                     copiar_fases, ejemplo_oculto, fijar_ejemplo_oculto)
from estilo import (FONDO, PANEL, LINEA, ALTO, LETRA, SUAVE, MENTA, ORO, ROJO, SELEC,
                    bloque, boton, campo, check, etiqueta, foto, foto_pil, fuente, menu_contextual, abrir_menu, px)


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

    def vista_actual(self):
        return getattr(self.vistas[-1][0], "_controlador", None)

    def abrir_vista(self, aceptar=None, controlador=None):
        self.vistas[-1][0].pack_forget()
        pagina = bloque(self.root, FONDO)
        pagina._controlador = controlador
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

    def tarjeta(self, ancho, alto, aceptar=None, controlador=None):
        pagina = self.abrir_vista(aceptar, controlador)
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
        vista = self.tarjeta(660, 600)
        area = bloque(vista)
        area.pack(fill="both", expand=True, padx=px(28), pady=px(22))
        cab = bloque(area)
        cab.pack(fill="x")
        etiqueta(cab, "Gestionar rutina", 22, LETRA, True).pack(side="left")
        boton(cab, "←  Volver", self.volver, tam=13, pady=6).pack(side="right")
        estado_ia = "● Visible para IA" if self.rutina.visible_ia else "○ Excluida de IA"
        etiqueta(area, f"{self.rutina.nombre}   ·   {estado_ia}", 14, MENTA, anchor="w").pack(
            fill="x", pady=(px(6), px(14)))

        def elegir(fn):
            self.volver()
            fn()

        opciones = [
            ("Gestor de todas las rutinas (ocultar / IA / borrar)…", self.abrir_gestor_rutinas),
            ("Copiar fases de esta rutina a otra…", lambda: self.abrir_copiar_fases(self.rutina)),
            ("Renombrar", lambda: self.renombrar(False)),
            ("Guardar una copia", lambda: self.renombrar(True)),
            ("Editar JSON", self.editar_json),
            ("Quitar visibilidad para IA" if self.rutina.visible_ia else "Dejar visible para IA",
             lambda: self.alternar_visible_ia(self.rutina)),
        ]
        if self.rutina.archivo:
            opciones.extend([
                ("Mostrar en desplegable" if self.rutina.oculta else "Ocultar del desplegable",
                 lambda: self.alternar_oculta(self.rutina)),
                ("Recargar desde JSON", self.recargar),
                ("Archivar rutina (papelera)", self.archivar),
                ("Eliminar rutina definitivamente", self.eliminar_rutina),
            ])
        elif len(self.rutinas) > 1:
            opciones.append(("Ocultar ejemplo integrado", self.ocultar_ejemplo))
        if ejemplo_oculto():
            opciones.append(("Mostrar ejemplo «Consulta por RUC»", self.restaurar_ejemplo))
        for nombre, fn in opciones:
            b = boton(area, nombre, lambda f=fn: elegir(f), anchor="w", pady=6)
            if nombre in ("Eliminar rutina definitivamente", "Ocultar ejemplo integrado"):
                b.config(fg=ROJO, activeforeground=ROJO)
            elif nombre == "Archivar rutina (papelera)":
                b.config(fg=ORO, activeforeground=ORO)
            elif nombre.startswith(("Gestor de todas", "Copiar fases")):
                b.config(fg=MENTA, activeforeground=MENTA)
            b.pack(fill="x", pady=px(3))

    def elegir_png(self, recibir, varios=False, recortar=None):
        return SelectorPNG(self, recibir, varios, recortar)


class SelectorPNG:
    """Selector interno del proyecto con acceso opcional a imágenes externas y recortador."""
    def __init__(self, panel, recibir, varios, recortar=None):
        self.panel = panel
        self.recibir = recibir
        self.varios = varios
        self.recortar_fn = recortar
        vista = panel.tarjeta(880, 560, self.aceptar, controlador=self)
        area = bloque(vista)
        area.pack(fill="both", expand=True, padx=px(24), pady=px(20))
        etiqueta(area, "Añadir imágenes" if varios else "Elegir una imagen", 22, LETRA, True).pack(anchor="w")
        barra = bloque(area)
        barra.pack(fill="x", pady=px(14))
        self.arriba = boton(barra, "↑  Subir", self.subir, tam=13, pady=6)
        self.arriba.pack(side="left")
        boton(barra, "Plantillas", lambda: self.abrir(RECURSOS), tam=13, pady=6).pack(side="left", padx=px(8))
        boton(barra, "Abrir archivo…", self.abrir_externo, tam=13, pady=6).pack(side="left")
        self.ruta = etiqueta(barra, "", 14, MENTA, anchor="w")
        self.ruta.pack(side="left", fill="x", expand=True, padx=(px(10), 0))
        pie = bloque(area)
        pie.pack(fill="x", side="bottom", pady=(px(14), 0))
        boton(pie, "Añadir" if varios else "Elegir", self.aceptar, True).pack(side="right")
        if recortar:
            boton(pie, "✂  Recortar", self.recortar_seleccion, tam=13, pady=8).pack(side="right", padx=(0, px(8)))
        boton(pie, "Volver", panel.volver).pack(side="right", padx=px(8))
        leyenda = ("Arrastra imágenes aquí o usa Ctrl/Mayús para elegir varias."
                   if varios else f"Hasta {MAX_LADO} × {MAX_LADO} px y 1 MB. Si supera el límite se adapta al recortar.")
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
        self.lista.bind("<Button-3>", self.menu_archivo)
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
                        and (p.is_dir() or p.suffix.lower() in recortes.FORMATOS)]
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
            return self.nota.config(text="Selecciona un archivo, abre otra carpeta o arrastra una imagen aquí.", fg=SUAVE)
        archivo = seleccion[0]
        if archivo.is_dir():
            return self.nota.config(text="Doble clic para abrir la carpeta.", fg=MENTA)
        try:
            img = leer_png(archivo)
            h, w = img.shape[:2]
            peso = recortes.formato_peso(archivo.stat().st_size)
            self.imagen.foto = foto(img, min(3, px(345)/w, px(190)/h))
            self.imagen.config(image=self.imagen.foto)
            self.nota.config(text=f"{archivo.name}  ·  {w} × {h} px  ·  {peso}\n✓ Listo para usar  ·  Selección: {len(seleccion)}", fg=MENTA)
        except (OSError, ValueError, cv.error):
            try:
                pil = recortes.abrir_imagen(archivo)
                w, h = pil.size
                peso = recortes.formato_peso(archivo.stat().st_size)
                self.imagen.foto = foto_pil(pil, min(1, px(345)/w, px(190)/h))
                self.imagen.config(image=self.imagen.foto)
                self.nota.config(
                    text=f"{archivo.name}  ·  {w} × {h} px  ·  {peso}\nSupera 500×500 / 1 MB o no es PNG: se abrirá el recortador.",
                    fg=ORO)
            except (OSError, ValueError) as e:
                self.nota.config(text=str(e), fg=ORO)

    def abrir_externo(self):
        tipos = [("Imágenes", "*.png *.jpg *.jpeg *.webp *.bmp")]
        if self.varios:
            rutas = filedialog.askopenfilenames(title="Elegir imágenes", filetypes=tipos)
            if rutas:
                self.panel.volver()
                self.recibir([Path(p) for p in rutas])
        else:
            ruta = filedialog.askopenfilename(title="Elegir una imagen", filetypes=tipos)
            if ruta:
                self.panel.volver()
                self.recibir(Path(ruta))

    def recortar_seleccion(self):
        seleccion = [p for p in self.seleccion() if not p.is_dir()]
        if not seleccion:
            return self.nota.config(text="Selecciona primero una imagen para recortar.", fg=ORO)
        if self.recortar_fn:
            self.panel.volver()
            self.recortar_fn(seleccion[0])

    def menu_archivo(self, event):
        i = self.lista.nearest(event.y)
        if i < 0 or i >= len(self.archivos):
            return
        self.lista.selection_clear(0, "end")
        self.lista.selection_set(i)
        self.preview()
        archivo = self.archivos[i]
        m = menu_contextual(self.lista)
        if archivo.is_dir():
            m.add_command(label="Abrir carpeta", command=lambda: self.abrir(archivo))
        else:
            m.add_command(label="Elegir", command=self.aceptar)
            if self.recortar_fn:
                m.add_command(label="✂  Recortar / adaptar a 500 × 500…", command=self.recortar_seleccion)
        abrir_menu(m, event.x_root, event.y_root)

    def recibir_archivos(self, rutas):
        imagenes = [p for p in rutas if recortes.es_imagen_soportada(p)]
        if not imagenes:
            return self.nota.config(text="Arrastra imágenes PNG, JPG, WebP o BMP.", fg=ORO)
        self.panel.volver()
        self.recibir(imagenes if self.varios else imagenes[0])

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


def _indice_rutina(lista, objetivo):
    if objetivo is None:
        return -1
    for i, item in enumerate(lista):
        if item is objetivo or (objetivo.archivo is not None and item.archivo == objetivo.archivo):
            return i
    return -1


class GestorRutinas:
    """Vista única para ver, ocultar, borrar, habilitar para el modelo IA y copiar fases entre rutinas."""
    def __init__(self, panel):
        self.panel = panel
        vista = panel.tarjeta(940, 600, self.abrir_seleccion, controlador=self)
        area = bloque(vista)
        area.pack(fill="both", expand=True, padx=px(24), pady=px(20))

        cab = bloque(area)
        cab.pack(fill="x", pady=(0, px(8)))
        etiqueta(cab, "Todas las rutinas", 22, LETRA, True).pack(side="left")
        boton(cab, "←  Volver", panel.volver, tam=13, pady=6).pack(side="right")
        self.resumen = etiqueta(area, "", 13, MENTA, anchor="w")
        self.resumen.pack(fill="x", pady=(0, px(12)))

        cuerpo = bloque(area)
        cuerpo.pack(fill="both", expand=True)

        izq = bloque(cuerpo)
        izq.pack(side="left", fill="both", expand=True, padx=(0, px(16)))
        self.lista = tk.Listbox(
            izq, bg=FONDO, fg=LETRA, font=fuente(13), bd=0,
            highlightthickness=1, highlightbackground=LINEA, highlightcolor=MENTA,
            selectbackground=SELEC, selectforeground=MENTA, exportselection=False,
            activestyle="none",
        )
        scroll = ttk.Scrollbar(izq, command=self.lista.yview)
        scroll.pack(side="right", fill="y")
        self.lista.config(yscrollcommand=scroll.set)
        self.lista.pack(fill="both", expand=True)
        self.lista.bind("<<ListboxSelect>>", self._actualizar_botones)
        self.lista.bind("<Double-Button-1>", lambda _: self.abrir_seleccion())
        self.lista.bind("<Delete>", lambda _: self.eliminar())

        der = bloque(cuerpo, width=px(265))
        der.pack(side="right", fill="y")
        der.pack_propagate(False)
        self.detalle = etiqueta(der, "", 13, SUAVE, wraplength=px(250), justify="left", anchor="w")
        self.detalle.pack(fill="x", pady=(0, px(12)))

        self.btn_abrir = boton(der, "Abrir en editor", self.abrir_seleccion, True, tam=13, pady=7)
        self.btn_abrir.pack(fill="x", pady=px(3))
        self.btn_ia = boton(der, "Visible para IA", self.alternar_ia, tam=13, pady=7)
        self.btn_ia.pack(fill="x", pady=px(3))
        self.btn_ocultar = boton(der, "Ocultar del desplegable", self.alternar_oculta, tam=13, pady=7)
        self.btn_ocultar.pack(fill="x", pady=px(3))
        self.btn_copiar = boton(der, "Copiar fases a otra…", self.copiar_fases_ui, tam=13, pady=7)
        self.btn_copiar.config(fg=MENTA, activeforeground=MENTA)
        self.btn_copiar.pack(fill="x", pady=px(3))
        self.btn_archivar = boton(der, "Archivar (papelera)", self.archivar, tam=13, pady=7)
        self.btn_archivar.config(fg=ORO, activeforeground=ORO)
        self.btn_archivar.pack(fill="x", pady=(px(10), px(3)))
        self.btn_eliminar = boton(der, "Eliminar definitivamente", self.eliminar, tam=13, pady=7)
        self.btn_eliminar.config(fg=ROJO, activeforeground=ROJO)
        self.btn_eliminar.pack(fill="x", pady=px(3))
        self.btn_restaurar = boton(der, "Mostrar ejemplo «Consulta por RUC»", self.restaurar_ejemplo, tam=12, pady=6)
        self.btn_restaurar.pack(fill="x", side="bottom", pady=(px(8), 0))

        idx_init = _indice_rutina(panel.rutinas, panel.rutina)
        self.refrescar(idx_init if idx_init >= 0 else 0)

    def _indice(self):
        sel = self.lista.curselection()
        return sel[0] if sel else -1

    def seleccionar_indice(self, idx):
        if 0 <= idx < len(self.panel.rutinas):
            self.lista.selection_clear(0, "end")
            self.lista.selection_set(idx)
            self.lista.see(idx)
            self._actualizar_botones()

    def _rutina_actual(self):
        i = self._indice()
        return self.panel.rutinas[i] if 0 <= i < len(self.panel.rutinas) else None

    def refrescar(self, seleccionar=0):
        self.lista.delete(0, "end")
        total = len(self.panel.rutinas)
        con_ia = sum(1 for r in self.panel.rutinas if r.visible_ia)
        ocultas = sum(1 for r in self.panel.rutinas if r.oculta)
        self.resumen.config(
            text=f"{total} rutinas  ·  {con_ia} visibles para el modelo IA  ·  {ocultas} ocultas del desplegable"
        )
        for r in self.panel.rutinas:
            tag_ia = "IA ✓" if r.visible_ia else "Sin IA"
            tag_vis = " · Oculta" if r.oculta else ""
            tag_base = " · Ejemplo" if r.archivo is None else ""
            self.lista.insert("end", f"  [{tag_ia}{tag_vis}{tag_base}]  {r.nombre}  ({len(r.pasos)} pasos)")
        if total:
            self.seleccionar_indice(min(max(0, seleccionar), total - 1))
        else:
            self._actualizar_botones()
        if ejemplo_oculto():
            self.btn_restaurar.pack(fill="x", side="bottom", pady=(px(8), 0))
        else:
            self.btn_restaurar.pack_forget()

    def _actualizar_botones(self, *_):
        r = self._rutina_actual()
        if r is None:
            self.detalle.config(text="Sin rutinas seleccionadas.")
            return
        origen = "Ejemplo integrado" if r.archivo is None else r.archivo.name
        self.detalle.config(
            text=f"{r.nombre}\n{len(r.pasos)} pasos  ·  {origen}\n"
                 f"Modelo IA: {'Sí (accesible)' if r.visible_ia else 'No (excluida)'}\n"
                 f"Desplegable: {'Oculta' if r.oculta else 'Visible'}"
        )
        self.btn_ia.config(text="Quitar del modelo IA" if r.visible_ia else "Dejar visible para IA")
        if r.archivo is None:
            self.btn_ocultar.config(text="Ocultar ejemplo integrado")
            self.btn_archivar.config(state="disabled")
            self.btn_eliminar.config(text="Ocultar ejemplo", state="normal" if len(self.panel.rutinas) > 1 else "disabled")
        else:
            self.btn_ocultar.config(text="Mostrar en desplegable" if r.oculta else "Ocultar del desplegable")
            self.btn_archivar.config(state="normal")
            self.btn_eliminar.config(text="Eliminar definitivamente", state="normal")

    def abrir_seleccion(self):
        i = self._indice()
        if i >= 0:
            self.panel.volver()
            self.panel.elegir(i)

    def alternar_ia(self):
        i = self._indice()
        r = self._rutina_actual()
        if r is not None:
            self.panel.alternar_visible_ia(r)
            self.refrescar(i)

    def alternar_oculta(self):
        i = self._indice()
        r = self._rutina_actual()
        if r is None:
            return
        if r.archivo is None:
            self.panel.elegir(i)
            self.panel.volver()
            self.panel.ocultar_ejemplo()
            return
        self.panel.alternar_oculta(r)
        self.refrescar(i)

    def copiar_fases_ui(self):
        r = self._rutina_actual()
        if r is not None:
            self.panel.volver()
            self.panel.abrir_copiar_fases(r)

    def archivar(self):
        i = self._indice()
        r = self._rutina_actual()
        if r is None or r.archivo is None:
            return

        def confirmar():
            try:
                r.archivar()
            except (ValueError, OSError) as exc:
                return self.panel.informar("No se archivó", str(exc)[:320])
            self._remover_de_lista(r, i, "Rutina archivada en datos/papelera.")

        self.panel.informar("Archivar rutina", f"¿Mover «{r.nombre}» a datos/papelera?", confirmar, "Archivar")

    def eliminar(self):
        i = self._indice()
        r = self._rutina_actual()
        if r is None:
            return
        if r.archivo is None:
            return self.alternar_oculta()

        def confirmar():
            try:
                r.eliminar()
            except (ValueError, OSError) as exc:
                return self.panel.informar("No se eliminó", str(exc)[:320])
            self._remover_de_lista(r, i, "Rutina eliminada de datos/.")

        self.panel.informar(
            "Eliminar rutina",
            f"¿Eliminar definitivamente «{r.nombre}»?\nSe borrará su JSON de datos/.",
            confirmar,
            "Eliminar",
        )

    def _remover_de_lista(self, rut, idx, msg):
        pos = _indice_rutina(self.panel.rutinas, rut)
        if pos >= 0:
            self.panel.rutinas.pop(pos)
        if not self.panel.rutinas:
            fijar_ejemplo_oculto(False)
            from rutinas import consulta
            self.panel.rutinas.append(consulta())
        visibles = [k for k, item in enumerate(self.panel.rutinas) if not item.oculta]
        self.panel.elegir(visibles[0] if visibles else 0)
        self.panel.estado(msg)
        self.refrescar(min(idx, len(self.panel.rutinas) - 1))

    def restaurar_ejemplo(self):
        self.panel.restaurar_ejemplo()
        self.refrescar(0)


class CopiarFases:
    """Copia fases completas o rangos de pasos de una rutina a otra (o a una nueva rutina)."""
    NUEVA = "+ Nueva rutina…"

    def __init__(self, panel, origen=None):
        self.panel = panel
        self.rutinas_ref = list(panel.rutinas)
        vista = panel.tarjeta(900, 600, self.aplicar, controlador=self)
        area = bloque(vista)
        area.pack(fill="both", expand=True, padx=px(24), pady=px(20))

        cab = bloque(area)
        cab.pack(fill="x", pady=(0, px(12)))
        etiqueta(cab, "Copiar fases entre rutinas", 22, LETRA, True).pack(side="left")
        boton(cab, "←  Volver", panel.volver, tam=13, pady=6).pack(side="right")

        fila_orig = bloque(area)
        fila_orig.pack(fill="x", pady=(0, px(8)))
        etiqueta(fila_orig, "Origen", 14, LETRA, True).pack(side="left", padx=(0, px(10)))
        self.combo_origen = ttk.Combobox(
            fila_orig, state="readonly", font=fuente(13), width=46,
            values=[f"{r.nombre}  ({len(r.pasos)} pasos)" for r in self.rutinas_ref],
        )
        idx_o = _indice_rutina(self.rutinas_ref, origen)
        self.combo_origen.current(idx_o if idx_o >= 0 else 0)
        self.combo_origen.bind("<<ComboboxSelected>>", lambda _: self._cargar_pasos())
        self.combo_origen.pack(side="left", fill="x", expand=True)

        herr = bloque(area)
        herr.pack(fill="x", pady=(0, px(6)))
        etiqueta(herr, "Pasos / fases a copiar (Ctrl o Shift para varios):", 13, SUAVE).pack(side="left")
        boton(herr, "Ninguno", lambda: self.lista_pasos.selection_clear(0, "end"), tam=12, pady=4).pack(side="right")
        boton(herr, "Todos", self.seleccionar_todos, tam=12, pady=4).pack(side="right", padx=(0, px(6)))
        self.hasta_var = tk.StringVar()
        self.desde_var = tk.StringVar()
        boton(herr, "Aplicar rango", self.seleccionar_rango, tam=12, pady=4).pack(side="right", padx=(0, px(10)))
        campo(herr, self.hasta_var, width=4).pack(side="right", padx=(0, px(4)))
        etiqueta(herr, "a", 12, SUAVE).pack(side="right", padx=(0, px(4)))
        campo(herr, self.desde_var, width=4).pack(side="right", padx=(0, px(4)))
        etiqueta(herr, "Del", 12, SUAVE).pack(side="right", padx=(0, px(4)))

        caja = bloque(area)
        caja.pack(fill="both", expand=True, pady=(0, px(10)))
        self.lista_pasos = tk.Listbox(
            caja, bg=FONDO, fg=LETRA, font=fuente(13), bd=0,
            highlightthickness=1, highlightbackground=LINEA, highlightcolor=MENTA,
            selectbackground=SELEC, selectforeground=MENTA,
            selectmode="extended", exportselection=False, activestyle="none",
        )
        sc = ttk.Scrollbar(caja, command=self.lista_pasos.yview)
        sc.pack(side="right", fill="y")
        self.lista_pasos.config(yscrollcommand=sc.set)
        self.lista_pasos.pack(fill="both", expand=True)

        fila_dest = bloque(area)
        fila_dest.pack(fill="x", pady=(0, px(6)))
        etiqueta(fila_dest, "Destino", 14, LETRA, True).pack(side="left", padx=(0, px(10)))
        self.opciones_dest = [self.NUEVA, *[f"{r.nombre}  ({len(r.pasos)} pasos)" for r in self.rutinas_ref]]
        self.combo_destino = ttk.Combobox(fila_dest, state="readonly", font=fuente(13), width=42,
                                          values=self.opciones_dest)
        self.combo_destino.current(0)
        self.combo_destino.bind("<<ComboboxSelected>>", self._actualizar_nueva)
        self.combo_destino.pack(side="left", fill="x", expand=True, padx=(0, px(8)))
        self.posicion = ttk.Combobox(fila_dest, state="readonly", font=fuente(13), width=12,
                                     values=("Al final", "Al inicio"))
        self.posicion.current(0)
        self.posicion.pack(side="right")

        self.fila_nueva = bloque(area)
        self.nombre_nueva = tk.StringVar(value=panel.nombre_unico("Flujo combinado"))
        etiqueta(self.fila_nueva, "Nombre nueva", 13, SUAVE).pack(side="left", padx=(0, px(8)))
        campo(self.fila_nueva, self.nombre_nueva).pack(side="left", fill="x", expand=True)
        self.fila_nueva.pack(fill="x", pady=(0, px(6)))

        pie = bloque(area)
        pie.pack(fill="x", side="bottom", pady=(px(6), 0))
        self.dejar_ia = tk.BooleanVar(value=True)
        check(pie, "Dejar rutina destino visible para el modelo IA", self.dejar_ia).pack(side="left")
        boton(pie, "Copiar fases", self.aplicar, True, tam=13, pady=7).pack(side="right")
        boton(pie, "Cancelar", panel.volver, tam=13, pady=7).pack(side="right", padx=(0, px(8)))

        self._cargar_pasos()

    def _rutina_origen(self):
        return self.rutinas_ref[self.combo_origen.current()]

    def elegir_destino_rutina(self, rutina):
        pos = _indice_rutina(self.rutinas_ref, rutina)
        if pos >= 0:
            self.combo_destino.current(pos + 1)
            self._actualizar_nueva()

    def _actualizar_nueva(self, *_):
        if self.combo_destino.current() == 0:
            self.fila_nueva.pack(fill="x", pady=(0, px(6)))
        else:
            self.fila_nueva.pack_forget()

    def _cargar_pasos(self):
        r = self._rutina_origen()
        self.lista_pasos.delete(0, "end")
        for i, p in enumerate(r.pasos, 1):
            self.lista_pasos.insert("end", f"  {i:02}  ·  {p.nombre}  [{p.tipo}]")
        self.desde_var.set("1" if r.pasos else "")
        self.hasta_var.set(str(len(r.pasos)) if r.pasos else "")
        self.seleccionar_todos()

    def seleccionar_todos(self):
        self.lista_pasos.selection_set(0, "end")

    def seleccionar_rango(self):
        try:
            a = max(1, int(self.desde_var.get().strip()))
            b = min(self.lista_pasos.size(), int(self.hasta_var.get().strip()))
        except ValueError:
            return
        self.lista_pasos.selection_clear(0, "end")
        if a <= b:
            self.lista_pasos.selection_set(a - 1, b - 1)

    def aplicar(self):
        origen = self._rutina_origen()
        indices = list(self.lista_pasos.curselection())
        dest_idx = self.combo_destino.current()
        if dest_idx == 0:
            nombre = self.nombre_nueva.get().strip() or self.panel.nombre_unico(origen.nombre + " · copia")
            destino = Rutina(nombre, visible_ia=self.dejar_ia.get())
        else:
            elegida = self.rutinas_ref[dest_idx - 1]
            destino = (elegida.copia() if elegida.archivo
                       else elegida.copia(self.panel.nombre_unico(elegida.nombre + " · copia")))
        insertar_en = 0 if self.posicion.current() == 1 else None
        try:
            resultado = copiar_fases(origen, destino, indices=indices, insertar_en=insertar_en)
            if self.dejar_ia.get():
                resultado.visible_ia = True
            self.panel.persistir(resultado, max(0, len(resultado.pasos) - 1))
        except (ValueError, OSError, cv.error) as exc:
            return self.panel.informar("No se pudieron copiar las fases", str(exc)[:320])
        self.panel.volver()
        self.panel.estado(f"Copiados {len(indices)} paso(s) en «{resultado.nombre}».")
