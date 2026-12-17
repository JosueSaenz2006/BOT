"""Acceso directo sin consola para Windows."""
import os
from pathlib import Path
import runpy
import sys

base = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
temp = base / ".tmp"
temp.mkdir(exist_ok=True)
os.environ["TEMP"] = os.environ["TMP"] = str(temp)
paquetes = base / ".venv" / "Lib" / "site-packages"
if paquetes.is_dir():
    sys.path.insert(1, str(paquetes))
runpy.run_path(str(base / "app.py"), run_name="__main__")
