"""Diagnóstico local, sin imprimir claves, contraseñas ni datos de facturas."""
import os,sys,tempfile
from pathlib import Path
from arranque import SERVICES,listening
def main():
    print("Administración360 EDU · Diagnóstico")
    ok=True
    try:
        import tkinter,flask,cryptography,reportlab,pyhanko,signxml,asn1crypto
        root=tkinter.Tk();root.withdraw();root.update_idletasks();root.destroy()
        print("Python y dependencias: correctos. Tkinter: correcto.")
    except Exception as e:
        print("Entorno o interfaz no disponible:",type(e).__name__);ok=False
    data=Path(os.environ.get("EDU_DATA",str(Path(__file__).resolve().parent/"datos-edu")))
    try:
        data.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryFile(dir=data) as f:f.write(b"EDU")
        print("Carpeta de datos: escritura correcta.")
    except OSError:
        print("Carpeta de datos: sin permiso de escritura.");ok=False
    for name,_,port,_ in SERVICES:
        busy=listening(port)
        print(f"{name} · puerto {port}: "+("ocupado (si el laboratorio está abierto es normal)" if busy else "libre"))
        if busy:ok=False
    print("Resultado: "+("preparado para iniciar" if ok else "revisar las incidencias indicadas"))
    return 0 if ok else 1
if __name__=="__main__":sys.exit(main())
