@echo off
setlocal
cd /d "%~dp0"
if not exist ".tmp" mkdir ".tmp"
set "TEMP=%CD%\.tmp"
set "TMP=%TEMP%"
set "PYTHONDONTWRITEBYTECODE=1"
if exist ".venv\Scripts\pythonw.exe" (
  ".venv\Scripts\python.exe" -B -c "import tkinter, numpy, cv2, PIL.ImageTk" 2>nul
  if errorlevel 1 goto error
  start "" ".venv\Scripts\pythonw.exe" "%CD%\app.py"
  exit /b
)
py -3 -B -c "import tkinter, numpy, cv2, PIL.ImageTk" 2>nul
if errorlevel 1 goto error
start "" pyw -3 -B "%CD%\app.py"
exit /b

:error
echo Faltan dependencias. Ejecuta Instalar.cmd y consulta docs\MANUAL.md.
pause
exit /b 1
