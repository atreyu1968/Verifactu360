"""Lanzador local para el curso. No instala ni expone servicios de red."""
import os,sys,socket,time,subprocess,threading,webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk,simpledialog,messagebox
BASE=Path(__file__).resolve().parent
DATA=Path(os.environ.get("EDU_DATA",str(BASE/"datos-edu"))).resolve()
SERVICES=(("Certifica360","app.py",8765),("AEAT360","aeat360.py",8766),("Facturación","facturacion.py",8767),("Coteja360","cotejo360.py",8768))
def listening(port):
    try:
        with socket.create_connection(("127.0.0.1",port),timeout=.3):return True
    except OSError:return False
def launch():
    root=tk.Tk();root.title("Administración360 EDU · Laboratorio del curso");root.geometry("780x540");root.minsize(630,460)
    processes=[];logs=[];stop=threading.Event();busy=False
    status=tk.StringVar(value="Laboratorio detenido.")
    ttk.Label(root,text="Administración360 EDU",font=("Segoe UI",22,"bold")).pack(pady=(18,4))
    tk.Label(root,text="SIMULACIÓN EDUCATIVA · SOLO IDENTIDADES FICTICIAS",bg="#fce8b5",pady=8).pack(fill="x")
    ttk.Label(root,textvariable=status,wraplength=700).pack(pady=12)
    buttons=ttk.Frame(root,padding=12);buttons.pack(fill="both",expand=True)
    links=[("Empresa, certificación y acreditación","http://127.0.0.1:8765/"),("Facturación gratuita","http://127.0.0.1:8767/libre"),("Facturación empresarial","http://127.0.0.1:8767/erp"),("NO VERI*FACTU","http://127.0.0.1:8767/no-vf"),("Cotejo","http://127.0.0.1:8768/cotejo"),("Inspección","http://127.0.0.1:8767/inspeccion")]
    def open_tool(script):
        env=os.environ.copy();env.pop("EDU_CA_PASSWORD",None);env["EDU_DATA"]=str(DATA)
        subprocess.Popen([sys.executable,str(BASE/script)],cwd=BASE,env=env)
    for i,(label,url) in enumerate(links):
        ttk.Button(buttons,text=label,command=lambda u=url:webbrowser.open(u)).grid(row=i//2,column=i%2,sticky="ew",padx=5,pady=5)
    ttk.Button(buttons,text="Configurador de certificados",command=lambda:open_tool("configurador.py")).grid(row=3,column=0,sticky="ew",padx=5,pady=5)
    ttk.Button(buttons,text="Firma360",command=lambda:open_tool("firma360.py")).grid(row=3,column=1,sticky="ew",padx=5,pady=5)
    buttons.columnconfigure(0,weight=1);buttons.columnconfigure(1,weight=1)
    def terminate():
        for p in reversed(processes):
            if p.poll() is None:p.terminate()
        for p in processes:
            try:p.wait(timeout=3)
            except subprocess.TimeoutExpired:p.kill();p.wait()
        processes.clear()
        for f in logs:f.close()
        logs.clear()
    def done(message):
        nonlocal busy
        busy=False;status.set(message);start.configure(state="normal");halt.configure(state="normal" if processes else "disabled")
    def start_worker(password):
        try:
            DATA.mkdir(parents=True,exist_ok=True)
            logdir=DATA/"logs";logdir.mkdir(exist_ok=True)
            for name,script,port in SERVICES:
                if stop.is_set():raise RuntimeError("Arranque cancelado")
                if listening(port):raise RuntimeError(f"Puerto {port} ocupado. Cierre la otra instancia.")
                env=os.environ.copy();env.pop("EDU_CA_PASSWORD",None);env["EDU_DATA"]=str(DATA);env["PYTHONUNBUFFERED"]="1"
                if script=="app.py":env["EDU_CA_PASSWORD"]=password
                log=open(logdir/(Path(script).stem+".log"),"ab");logs.append(log)
                p=subprocess.Popen([sys.executable,str(BASE/script)],cwd=BASE,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0));processes.append(p)
                deadline=time.monotonic()+35
                while time.monotonic()<deadline and not stop.is_set():
                    if p.poll() is not None:raise RuntimeError(f"{name} no arrancó. Consulte {log.name}.")
                    if listening(port):break
                    time.sleep(.25)
                else:raise RuntimeError(f"{name} no está disponible.")
            root.after(0,lambda:done("Laboratorio iniciado. Seleccione una aplicación."))
        except Exception as e:
            terminate();msg=str(e);root.after(0,lambda:done(msg))
    def start_all():
        nonlocal busy
        if busy or processes:return
        password=simpledialog.askstring("Autoridad educativa","Contraseña de la CA (mínimo 12 caracteres). Utilice la misma en arranques posteriores.",show="*",parent=root)
        if password is None:return
        if len(password)<12:messagebox.showerror("Contraseña","Mínimo 12 caracteres.");return
        busy=True;stop.clear();status.set("Iniciando servicios locales…");start.configure(state="disabled");halt.configure(state="disabled")
        threading.Thread(target=start_worker,args=(password,),daemon=True).start()
    def halt_all():
        if busy:return
        terminate();done("Laboratorio detenido. Datos conservados.")
    def close():
        if busy:messagebox.showinfo("Arranque en curso","Cierre cuando termine el arranque o se muestre un error.");return
        halt_all();root.destroy()
    controls=ttk.Frame(root);controls.pack(pady=12)
    start=ttk.Button(controls,text="Iniciar laboratorio",command=start_all);start.pack(side="left",padx=6)
    halt=ttk.Button(controls,text="Detener laboratorio",command=halt_all,state="disabled");halt.pack(side="left",padx=6)
    root.protocol("WM_DELETE_WINDOW",close);root.mainloop()
if __name__=="__main__":
    os.umask(0o077);launch()
