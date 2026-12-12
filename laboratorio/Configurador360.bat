@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo No se encuentra el entorno virtual del laboratorio.
  echo Complete primero la instalacion segun README.md.
  pause
  exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" "%~dp0configurador.py"
