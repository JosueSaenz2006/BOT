"""Controles y vista previa compartidos por el panel y los editores."""
import tkinter as tk
import cv2 as cv
from PIL import Image, ImageTk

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
    return foto_pil(rgb, zoom)


def foto_pil(rgb, zoom=1):
    if zoom != 1:
        rgb = rgb.resize((max(1, round(rgb.width*zoom)), max(1, round(rgb.height*zoom))), Image.Resampling.LANCZOS)
    return ImageTk.PhotoImage(rgb)


def menu_contextual(padre):
    return tk.Menu(padre, tearoff=0, bg=ALTO, fg=LETRA, activebackground=SELEC,
                   activeforeground=MENTA, disabledforeground=SUAVE, bd=0,
                   relief="flat", font=fuente(13))


def abrir_menu(menu, x, y):
    try:
        menu.tk_popup(x, y)
    finally:
        menu.grab_release()


def objetivo(canvas, detalle, limite=3, vacio="Ⅱ    Intervención manual"):
    canvas.mapa = None
    canvas.delete("all")
    w, h = int(canvas["width"]), int(canvas["height"])
    for i in range(w//2 % px(18), w, px(18)):
        for j in range(h//2 % px(18), h, px(18)):
            canvas.create_rectangle(i, j, i+1, j+1, fill="#243348", width=0)
    if detalle is None:
        canvas.create_text(w//2, h//2, text=vacio, fill=ORO, font=fuente(16, True))
        return
    imagen, (x, y) = detalle
    ih, iw = imagen.shape[:2]
    escala = min(px(limite), (w-px(30))/iw, (h-px(24))/ih)
    canvas.foto = foto(imagen, escala)
    canvas.create_image(w//2, h//2, image=canvas.foto)
    cw, ch = canvas.foto.width(), canvas.foto.height()
    a, b = w//2-cw//2, h//2-ch//2
    canvas.mapa = (a, b, cw, ch, iw, ih)
    cx, cy = a+int((x+.5)*cw/iw), b+int((y+.5)*ch/ih)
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



def punto_canvas(canvas, x, y):
    if not getattr(canvas, "mapa", None):
        return None
    a, b, cw, ch, iw, ih = canvas.mapa
    if a <= x < a+cw and b <= y < b+ch:
        return (x-a)*iw//cw, (y-b)*ih//ch
    return None
