@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo Ejecute primero Instalar360.bat.
  pause
  exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" "%~dp0Inicio360.py"
