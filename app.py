"""Inicio de Vision Bot para Windows 10/11."""
import sys
if sys.platform != "win32":
    raise SystemExit("Vision Bot requiere Windows.")

import windows
windows.dpi()

import tkinter as tk
from interfaz import Panel


if __name__ == "__main__":
    root = tk.Tk()
    Panel(root)
    root.mainloop()
