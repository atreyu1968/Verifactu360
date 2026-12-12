@echo off
setlocal
cd /d "%~dp0"
echo Administracion360 EDU - Preparacion del laboratorio
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 (
    echo Se requiere Python 3.12 para Windows con Tkinter y el lanzador py.
    echo Descarga oficial: https://www.python.org/downloads/windows/
    pause
    exit /b 1
  )
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo No se pudieron instalar las dependencias.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -c "import tkinter,flask,cryptography,reportlab,pyhanko,signxml,asn1crypto"
if errorlevel 1 (
  echo Entorno incompleto. Revise la instalacion de Python y dependencias.
  pause
  exit /b 1
)
echo Preparacion finalizada. Abra Iniciar360.bat.
pause
