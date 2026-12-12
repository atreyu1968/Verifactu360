"""Supervisor del laboratorio, compartido por el lanzador y las pruebas."""
import os,sys,socket,time,subprocess,http.client
from pathlib import Path
BASE=Path(__file__).resolve().parent
SERVICES=(("Certifica360","app.py",8765,"/ca.pem"),("AEAT360","aeat360.py",8766,None),("Facturación","facturacion.py",8767,"/erp"),("Coteja360","cotejo360.py",8768,"/cotejo"))
def listening(port):
    try:
        with socket.create_connection(("127.0.0.1",port),timeout=.3):return True
    except OSError:return False
def ready(port,path):
    if path is None:return listening(port)
    conn=http.client.HTTPConnection("127.0.0.1",port,timeout=1)
    try:
        conn.request("GET",path)
        with conn.getresponse() as r:return r.status==200
    except (OSError,http.client.HTTPException):return False
    finally:conn.close()
class Supervisor:
    def __init__(self,data):
        self.data=Path(data).resolve();self.processes=[];self.logs=[]
    def running(self):
        return len(self.processes)==len(SERVICES) and all(p.poll() is None for p in self.processes)
    def start(self,password):
        if self.processes:raise RuntimeError("Ya existe una instancia del laboratorio.")
        if len(password)<12:raise ValueError("Contraseña educativa de al menos 12 caracteres.")
        # No iniciar ningún proceso si uno de los puertos está ocupado.
        for _,_,port,_ in SERVICES:
            if listening(port):raise RuntimeError(f"Puerto {port} ocupado. Cierre la otra instancia.")
        self.data.mkdir(parents=True,exist_ok=True)
        logdir=self.data/"logs";logdir.mkdir(exist_ok=True)
        try:
            for name,script,port,path in SERVICES:
                env=os.environ.copy();env.pop("EDU_CA_PASSWORD",None);env["EDU_DATA"]=str(self.data);env["PYTHONUNBUFFERED"]="1"
                if script=="app.py":env["EDU_CA_PASSWORD"]=password
                log=open(logdir/(Path(script).stem+".log"),"ab");self.logs.append(log)
                exe=Path(sys.executable)
                # El lanzador se inicia con pythonw.exe; los servidores necesitan consola
                # redirigida para conservar su diagnóstico en disco.
                if exe.name.lower()=="pythonw.exe" and exe.with_name("python.exe").is_file():exe=exe.with_name("python.exe")
                p=subprocess.Popen([str(exe),str(BASE/script)],cwd=BASE,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                self.processes.append(p)
                deadline=time.monotonic()+45
                while time.monotonic()<deadline:
                    if p.poll() is not None:raise RuntimeError(f"{name} no arrancó. Consulte {log.name}.")
                    if ready(port,path):break
                    time.sleep(.25)
                else:raise RuntimeError(f"{name} no está disponible. Consulte {log.name}.")
            if not self.running():raise RuntimeError("Un servicio se ha detenido durante el arranque.")
        except BaseException:
            self.stop();raise
    def stop(self):
        for p in reversed(self.processes):
            if p.poll() is None:p.terminate()
        for p in self.processes:
            try:p.wait(timeout=5)
            except subprocess.TimeoutExpired:p.kill();p.wait(timeout=5)
        self.processes.clear()
        for f in self.logs:f.close()
        self.logs.clear()
