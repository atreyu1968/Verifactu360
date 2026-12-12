"""Lanzador local para el curso. No instala ni expone servicios de red."""
import os,sys,subprocess,threading,webbrowser
from arranque import Supervisor
from pathlib import Path
import tkinter as tk
from tkinter import ttk,simpledialog,messagebox
BASE=Path(__file__).resolve().parent
DATA=Path(os.environ.get("EDU_DATA",str(BASE/"datos-edu"))).resolve()
def launch():
    root=tk.Tk();root.title("Administración360 EDU · Laboratorio del curso");root.geometry("900x600");root.minsize(720,520);root.configure(bg="#f1f5f8")
    supervisor=Supervisor(DATA);busy=False;tools=[]
    status=tk.StringVar(value="Laboratorio detenido.")
    header=tk.Frame(root,bg="#102e47");header.pack(fill="x")
    tk.Label(header,text="Administración360 EDU",font=("Segoe UI",23,"bold"),bg="#102e47",fg="white",anchor="w",padx=20,pady=12).pack(fill="x")
    tk.Label(header,text="VERI*FACTU · Aplicación práctica en Canarias",font=("Segoe UI",11),bg="#102e47",fg="#f1d184",anchor="w",padx=20,pady=4).pack(fill="x")
    tk.Label(root,text="SIMULACIÓN EDUCATIVA · SOLO IDENTIDADES FICTICIAS",bg="#fce8b5",pady=8).pack(fill="x")
    ttk.Label(root,textvariable=status,wraplength=700).pack(pady=12)
    buttons=ttk.Frame(root,padding=12);buttons.pack(fill="both",expand=True)
    links=[("Sede de certificación · Certifica360","http://127.0.0.1:8765/"),("Sede tributaria · AEAT360","http://127.0.0.1:8768/sede"),("Acreditación de identidad","http://127.0.0.1:8765/acreditacion"),("Facturación gratuita","http://127.0.0.1:8767/libre"),("Facturación empresarial","http://127.0.0.1:8767/erp"),("NO VERI*FACTU","http://127.0.0.1:8767/no-vf"),("Cotejo","http://127.0.0.1:8768/cotejo"),("Inspección","http://127.0.0.1:8767/inspeccion")]
    def open_tool(script):
        env=os.environ.copy();env.pop("EDU_CA_PASSWORD",None);env["EDU_DATA"]=str(DATA)
        subprocess.Popen([sys.executable,str(BASE/script)],cwd=BASE,env=env)
    def add_button(label,command,row,column):
        b=ttk.Button(buttons,text=label,command=command,state="disabled")
        b.grid(row=row,column=column,sticky="ew",padx=5,pady=5);tools.append(b)
    for i,(label,url) in enumerate(links):
        add_button(label,lambda u=url:webbrowser.open(u),i//2,i%2)
    add_button("Configurador de certificados",lambda:open_tool("configurador.py"),4,0)
    add_button("Firma360",lambda:open_tool("firma360.py"),4,1)
    buttons.columnconfigure(0,weight=1);buttons.columnconfigure(1,weight=1)
    for i in range(5):buttons.rowconfigure(i,weight=1)
    def done(message):
        nonlocal busy
        busy=False;status.set(message)
        active=supervisor.running()
        start.configure(state="disabled" if supervisor.processes else "normal")
        halt.configure(state="normal" if supervisor.processes else "disabled")
        for b in tools:b.configure(state="normal" if active else "disabled")
    def start_worker(password):
        try:
            supervisor.start(password)
            root.after(0,lambda:done("Laboratorio iniciado. Seleccione una aplicación."))
        except Exception as e:
            msg=str(e);root.after(0,lambda:done(msg))
            root.after(0,lambda:messagebox.showerror("No se pudo iniciar el laboratorio",msg+"\n\nRevise la carpeta de diagnóstico. No borre sus datos."))
    def start_all():
        nonlocal busy
        if busy or supervisor.processes:return
        password=simpledialog.askstring("Autoridad educativa","Contraseña de la CA (mínimo 12 caracteres). Utilice la misma en arranques posteriores.",show="*",parent=root)
        if password is None:return
        if len(password)<12:messagebox.showerror("Contraseña","Mínimo 12 caracteres.");return
        busy=True;status.set("Iniciando servicios locales…");start.configure(state="disabled");halt.configure(state="disabled")
        threading.Thread(target=start_worker,args=(password,),daemon=True).start()
    def halt_all():
        if busy:return
        supervisor.stop();done("Laboratorio detenido. Datos conservados.")
    def close():
        if busy:messagebox.showinfo("Arranque en curso","Cierre cuando termine el arranque o se muestre un error.");return
        halt_all();root.destroy()
    controls=ttk.Frame(root);controls.pack(pady=12)
    start=ttk.Button(controls,text="Iniciar laboratorio",command=start_all);start.pack(side="left",padx=6)
    halt=ttk.Button(controls,text="Detener laboratorio",command=halt_all,state="disabled");halt.pack(side="left",padx=6)
    def monitor():
        if not busy and supervisor.processes and not supervisor.running():
            done("Un servicio se ha detenido. Pulse Detener laboratorio y revise los registros antes de reiniciar.")
        root.after(1500,monitor)
    root.after(1500,monitor)
    root.protocol("WM_DELETE_WINDOW",close);root.mainloop()
if __name__=="__main__":
    os.umask(0o077)
    if os.name=="nt":
        import ctypes
        from ctypes import wintypes
        k=ctypes.WinDLL("kernel32",use_last_error=True)
        k.CreateMutexW.argtypes=[ctypes.c_void_p,wintypes.BOOL,wintypes.LPCWSTR]
        k.CreateMutexW.restype=wintypes.HANDLE
        k.CloseHandle.argtypes=[wintypes.HANDLE]
        handle=k.CreateMutexW(None,False,r"Local\Administracion360EDU_Launcher")
        if not handle:
            messagebox.showerror("Administración360 EDU","No se pudo iniciar el control de instancia.")
            sys.exit(1)
        if ctypes.get_last_error()==183:
            k.CloseHandle(handle)
            messagebox.showinfo("Administración360 EDU","El lanzador ya está abierto.")
            sys.exit(0)
        try:launch()
        finally:k.CloseHandle(handle)
    else:launch()
