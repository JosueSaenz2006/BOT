@echo off
setlocal
cd /d "%~dp0"
if not exist ".tmp" mkdir ".tmp"
set "TEMP=%CD%\.tmp"
set "TMP=%TEMP%"
set "PYTHONDONTWRITEBYTECODE=1"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
if not exist ".venv\Scripts\python.exe" (
  py -3.13 -m venv .venv
  if errorlevel 1 goto error
)
".venv\Scripts\python.exe" -m pip install --no-cache-dir --only-binary=:all: -r requirements.txt
if errorlevel 1 goto error
".venv\Scripts\python.exe" -c "import tkinter, cv2, numpy, PIL.ImageTk"
if errorlevel 1 goto error
echo Vision Bot esta listo. Abre Iniciar.cmd.
exit /b 0

:error
echo Revisa Python 3.13 con Tkinter, el lanzador py y la conexion. Consulta docs\MANUAL.md.
if /i not "%~1"=="--sin-pausa" pause
exit /b 1
