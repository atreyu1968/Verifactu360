"""Construcción de una distribución portátil reproducible en un runner Windows."""
import hashlib, json, os, shutil, struct, subprocess, sys
from pathlib import Path
BASE=Path(__file__).resolve().parent
def run(*args,env=None,cwd=None):
    subprocess.run([str(x) for x in args],check=True,env=env,cwd=cwd)
def build(target):
    if sys.platform!="win32" or sys.version_info[:2]!=(3,12) or struct.calcsize("P")!=8:
        raise RuntimeError("Construir con Python 3.12 x64 en Windows.")
    target=Path(target).resolve()
    if target.exists():raise FileExistsError(target)
    runtime=target/"runtime"
    source=Path(sys.base_prefix)
    def ignore(path,names):
        result=[n for n in names if n=="__pycache__"]
        if Path(path)==source/"Lib":result+=["site-packages"]
        return result
    shutil.copytree(source,runtime,ignore=ignore)
    site=runtime/"Lib"/"site-packages";site.mkdir(exist_ok=True)
    run(sys.executable,"-m","pip","install","--disable-pip-version-check","--only-binary=:all:","--target",site,"-r",BASE/"requirements.txt","requests")
    for p in BASE.iterdir():
        if p.is_file() and p.suffix.lower() in (".py",".bat",".md",".txt") and p.name!="build_portable.py":
            shutil.copy2(p,target/p.name)
    (target/"Iniciar360.bat").write_text(r'''@echo off
setlocal
cd /d "%~dp0"
set "PYTHONHOME=%~dp0runtime"
set "PYTHONPATH="
set "PYTHONNOUSERSITE=1"
set "PYTHONUTF8=1"
set "EDU_DATA=%~dp0datos-edu"
if exist "%~dp0instalado.flag" set "EDU_DATA=%LOCALAPPDATA%\Administracion360 EDU\datos-edu"
if not exist "runtime\pythonw.exe" (
  echo Extraiga todo el ZIP antes de iniciar.
  pause
  exit /b 1
)
if /i "%~1"=="--comprobar" (
  runtime\python.exe diagnostico360.py
  if errorlevel 1 exit /b 1
  exit /b 0
)
start "" "%~dp0runtime\pythonw.exe" "%~dp0Inicio360.py"
''',encoding="ascii")
    # No ejecutar la instalación antigua ni accesos que requieren .venv.
    for name in ("Instalar360.bat","Configurador360.bat","Firma360.bat"):
        (target/name).unlink(missing_ok=True)
    (target/"Diagnostico360.bat").write_text('@echo off\ncall "%~dp0Iniciar360.bat" --comprobar\npause\n',encoding="ascii")
    env=os.environ.copy();env.update(PYTHONHOME=str(runtime),PYTHONNOUSERSITE="1",PYTHONUTF8="1",PYTHONPATH="")
    run(runtime/"python.exe","-c","import sys,tkinter,flask,cryptography,reportlab,pyhanko,signxml,asn1crypto; print(sys.prefix)",env=env,cwd=target)
    versions=subprocess.check_output([str(runtime/"python.exe"),"-c","import importlib.metadata as m,json;print(json.dumps(sorted((d.metadata['Name'],d.version) for d in m.distributions()),indent=2))"],env=env,cwd=target)
    (target/"DEPENDENCIAS.json").write_bytes(versions)
    (target/"LEEME.txt").write_text("""ADMINISTRACION360 EDU · Edicion portatil Windows x64
1. Extraiga TODO el ZIP en una carpeta local de su usuario.
2. Abra Iniciar360.bat (no necesita instalar Python).
3. Pulse Iniciar laboratorio y cree una contrasena EDU exclusiva (12 caracteres o mas).
4. Conserve la misma contrasena y carpeta datos-edu durante las seis unidades.
5. Cierre Firma360 y Configurador antes de detener el laboratorio.
6. Si falla el arranque, abra Diagnostico360.bat y revise datos-edu/logs.
No se necesita Internet para las practicas; las fuentes oficiales si lo requieren.
No use datos reales, no publique los puertos 8765-8768, no instale la CA globalmente.
No copie datos-edu a carpetas compartidas. Haga copia privada protegida con los servicios detenidos.
No es software fiscal conforme ni un instalador firmado. Si el centro bloquea su ejecucion,
solicite autorizacion TIC; no desactive los controles de seguridad.
""",encoding="utf-8")
    print("Distribucion creada:",target)
if __name__=="__main__":
    build(sys.argv[1])
