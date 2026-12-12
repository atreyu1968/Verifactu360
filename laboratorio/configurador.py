"""Configurador Certifica360 EDU. Solo trabaja con la CA privada local fijada por el laboratorio."""
import os, re, json, ssl, http.client, webbrowser, secrets, tempfile, http.cookiejar, urllib.request
from pathlib import Path
from datetime import datetime, timezone
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID

DATA=Path(os.environ.get("EDU_DATA","./datos-edu")).resolve()
BASE="http://127.0.0.1:8765"
SID=re.compile(r"SOL-EDU-[A-F0-9]{12}")
def validate_password(p):
    if not isinstance(p,str) or len(p)<12 or len(p.encode())>128:raise ValueError("Contraseña educativa de 12 caracteres como mínimo y 128 bytes como máximo.")
    return p.encode()
def write_new(path,data):
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as stream:stream.write(data)
def request_files(folder,password):
    folder=Path(folder);pw=validate_password(password)
    keyfile,csrfile=folder/"clave-edu.pem",folder/"solicitud.pem"
    if keyfile.exists() or csrfile.exists():raise ValueError("Utilice una carpeta nueva para cada solicitud.")
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    csr=x509.CertificateSigningRequestBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"SOLICITUD EDU")])).sign(key,hashes.SHA256())
    write_new(keyfile,key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(pw)))
    write_new(csrfile,csr.public_bytes(serialization.Encoding.PEM))
    return csrfile
def local_get(path):
    if path!="/ca.pem" and path!="/crl.pem" and not re.fullmatch(r"/(?:certificado|estado)/SOL-EDU-[A-F0-9]{12}",path):raise ValueError("Ruta no permitida.")
    conn=http.client.HTTPConnection("127.0.0.1",8765,timeout=5)
    try:
        conn.request("GET",path)
        res=conn.getresponse();data=res.read(1024*1024+1)
        if res.status!=200 or len(data)>1024*1024:raise ValueError("Servicio local no disponible o solicitud todavía no emitida.")
        return data
    finally:conn.close()
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):return None
def prepare_request():
    trusted_ca()
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),NoRedirect())
    with opener.open(BASE+"/configurador/solicitud",timeout=10) as res:
        data=json.loads(res.read(65537))
    return opener,data
def submit_request(opener,settings,folder,password,empresa,tipo):
    if empresa not in {e["id"] for e in settings["empresas"]} or tipo not in settings["tipos"]:raise ValueError("Empresa o tipo de certificado incorrectos.")
    csr=request_files(folder,password).read_bytes()
    boundary="EDU"+secrets.token_hex(24)
    fields={"csrf":settings["csrf"],"empresa":empresa,"tipo":tipo}
    body=b""
    for name,value in fields.items():
        body+=(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n").encode()
    body+=(f"--{boundary}\r\nContent-Disposition: form-data; name=\"csr\"; filename=\"solicitud.pem\"\r\nContent-Type: application/x-pem-file\r\n\r\n").encode()+csr+f"\r\n--{boundary}--\r\n".encode()
    req=urllib.request.Request(BASE+"/solicitud?configurador=1",data=body,headers={"Content-Type":"multipart/form-data; boundary="+boundary},method="POST")
    with opener.open(req,timeout=10) as res:
        if res.status!=201:raise ValueError("No se confirmó la solicitud.")
        expediente=json.loads(res.read(65537))["expediente"]
    if not SID.fullmatch(expediente):raise ValueError("Código de expediente no válido.")
    write_new(Path(folder)/"expediente.txt",(expediente+"\n").encode("ascii"))
    return expediente
def inspect_cert(raw,ca_raw,crl_raw):
    cert=x509.load_pem_x509_certificate(raw);ca=x509.load_pem_x509_certificate(ca_raw)
    if not ca.extensions.get_extension_for_class(x509.BasicConstraints).value.ca:raise ValueError("Autoridad no válida.")
    ca.verify_directly_issued_by(ca);cert.verify_directly_issued_by(ca)
    if cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca:raise ValueError("No se admite un certificado de autoridad.")
    if ExtendedKeyUsageOID.CLIENT_AUTH not in cert.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value:raise ValueError("Uso de certificado incorrecto.")
    crl=x509.load_pem_x509_crl(crl_raw)
    now=datetime.now(timezone.utc)
    if crl.issuer!=ca.subject or not crl.is_signature_valid(ca.public_key()) or not crl.last_update_utc<=now<=crl.next_update_utc:raise ValueError("CRL incorrecta o desactualizada.")
    if not ca.not_valid_before_utc<=now<=ca.not_valid_after_utc:raise ValueError("Autoridad fuera de vigencia.")
    status="Revocado" if crl.get_revoked_certificate_by_serial_number(cert.serial_number) else "Vigente" if cert.not_valid_before_utc<=now<=cert.not_valid_after_utc else "Fuera de vigencia"
    return cert,ca,status
def package_bytes(folder,password,p12_password,cert_raw,ca_raw,crl_raw):
    cert,ca,status=inspect_cert(cert_raw,ca_raw,crl_raw)
    if status!="Vigente":raise ValueError("Certificado "+status.lower())
    key=serialization.load_pem_private_key((Path(folder)/"clave-edu.pem").read_bytes(),password=validate_password(password))
    if key.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)!=cert.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo):raise ValueError("El certificado no corresponde a esta clave.")
    return pkcs12.serialize_key_and_certificates(b"Certifica360 EDU - solo laboratorio",key,cert,[ca],serialization.BestAvailableEncryption(validate_password(p12_password)))
def trusted_ca():
    # Trust is pinned to the local installation file, not to an arbitrary downloaded CA.
    pinned=(DATA/"ca-cert.pem").read_bytes()
    remote=local_get("/ca.pem")
    if x509.load_pem_x509_certificate(pinned).fingerprint(hashes.SHA256())!=x509.load_pem_x509_certificate(remote).fingerprint(hashes.SHA256()):raise ValueError("La autoridad local no coincide con la instalación.")
    return pinned
def launch():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, simpledialog
    root=tk.Tk();root.title("Configurador Certifica360 EDU");root.geometry("900x660");root.minsize(720,580)
    style=ttk.Style(root);style.configure("TButton",padding=8);style.configure("Title.TLabel",font=("Segoe UI",19,"bold"),foreground="#245d84")
    top=tk.Frame(root,bg="#245d84",padx=20,pady=14);top.pack(fill="x")
    tk.Label(top,text="Certifica360 EDU  |  Configurador",fg="white",bg="#245d84",font=("Segoe UI",19,"bold")).pack(anchor="w")
    tk.Label(root,text="SIMULACIÓN EDUCATIVA · SIN VALIDEZ LEGAL · NO USE CERTIFICADOS REALES",bg="#fce8b5",fg="#654500",pady=8,wraplength=680).pack(fill="x")
    body=ttk.Frame(root,padding=18);body.pack(fill="both",expand=True)
    folder=tk.StringVar();sid=tk.StringVar();status=tk.StringVar(value="Comience con Solicitar certificado automáticamente.")
    def ask_password(title):
        p=simpledialog.askstring(title,"Contraseña educativa (mínimo 12 caracteres):",show="*",parent=root)
        if p is None:raise InterruptedError()
        validate_password(p);return p
    def new_password(title):
        p=ask_password(title);q=simpledialog.askstring(title,"Repita la contraseña:",show="*",parent=root)
        if q!=p:raise ValueError("Las contraseñas no coinciden.")
        return p
    def safe(fn):
        def run():
            try:fn()
            except InterruptedError:return
            except Exception as e:messagebox.showerror("Certifica360 EDU",str(e),parent=root)
        return run
    def choose():
        d=filedialog.askdirectory(parent=root)
        if d:
            folder.set(d)
            receipt=Path(d)/"expediente.txt"
            if receipt.is_file():
                v=receipt.read_text(encoding="ascii").strip()
                if SID.fullmatch(v):sid.set(v)
    def generate():
        if not folder.get():raise ValueError("Seleccione carpeta.")
        trusted_ca()
        p=new_password("Proteger clave privada")
        request_files(folder.get(),p);status.set("CSR preparada. Adjunte únicamente solicitud.pem en la sede.")
        messagebox.showinfo("Solicitud preparada","Se han generado clave-edu.pem (cifrada) y solicitud.pem. La clave nunca se envía.",parent=root)
    def automatic():
        opener,settings=prepare_request()
        companies=settings["empresas"];types=settings["tipos"]
        if not companies:raise ValueError("No hay empresas educativas disponibles.")
        dialog=tk.Toplevel(root);dialog.title("Solicitud de certificado educativo");dialog.transient(root);dialog.grab_set()
        dialog.columnconfigure(0,weight=1)
        ttk.Label(dialog,text="Empresa ficticia",padding=8).grid(row=0,column=0,sticky="w")
        company=ttk.Combobox(dialog,state="readonly",width=58,values=[e["nombre"]+" ("+e["id"]+")" for e in companies]);company.grid(row=1,column=0,padx=12,pady=4,sticky="ew")
        company.current(next((i for i,e in enumerate(companies) if e["id"]=="EMP-EDU-0001"),0))
        ttk.Label(dialog,text="Tipo de certificado",padding=8).grid(row=2,column=0,sticky="w")
        keys=list(types);kind=ttk.Combobox(dialog,state="readonly",values=[types[k] for k in keys]);kind.grid(row=3,column=0,padx=12,pady=4,sticky="ew");kind.current(keys.index("representante"))
        result=[]
        def accept():
            result.append((companies[company.current()]["id"],keys[kind.current()]));dialog.destroy()
        ttk.Button(dialog,text="Continuar",command=accept).grid(row=4,column=0,padx=12,pady=12,sticky="e")
        root.wait_window(dialog)
        if not result:return
        parent=filedialog.askdirectory(parent=root,title="Seleccione dónde guardar sus credenciales educativas")
        if not parent:return
        p=new_password("Proteger clave privada educativa")
        d=Path(tempfile.mkdtemp(prefix="Certificado-EDU-",dir=parent))
        folder.set(str(d));sid.set("")
        try:
            v=submit_request(opener,settings,d,p,*result[0])
        except Exception as e:
            status.set("Solicitud no confirmada. Conserve la carpeta y revise Acreditación antes de repetir.")
            raise ValueError("No se confirmó la solicitud. Los archivos locales se conservan en "+str(d)+". Revise si existe expediente en Acreditación antes de repetir.") from e
        sid.set(v);status.set("Solicitud registrada: "+v+". Complete la acreditación y emisión.")
        messagebox.showinfo("Solicitud registrada","Expediente: "+v+"\nLa clave privada permanece cifrada en su carpeta. Ahora debe acreditar la identidad ficticia.",parent=root)
        webbrowser.open(BASE+"/acreditacion")
    def open_site(path):webbrowser.open(BASE+path)
    def get_sid():
        v=sid.get().strip().upper()
        if not SID.fullmatch(v):raise ValueError("Introduzca el código SOL-EDU de la solicitud.")
        return v
    def get_cert():
        v=get_sid();ca=trusted_ca();raw=local_get("/certificado/"+v);crl=local_get("/crl.pem")
        cert,_,state=inspect_cert(raw,ca,crl)
        return v,raw,ca,crl,cert,state
    def export():
        if not folder.get():raise ValueError("Seleccione la carpeta de la clave privada.")
        v,raw,ca,crl,cert,state=get_cert()
        if state!="Vigente":raise ValueError("Certificado "+state.lower())
        p=ask_password("Desbloquear clave privada");q=new_password("Proteger copia P12")
        data=package_bytes(folder.get(),p,q,raw,ca,crl)
        path=filedialog.asksaveasfilename(parent=root,defaultextension=".p12",initialfile=v+".p12",filetypes=[("PKCS#12 educativo","*.p12")])
        if not path:return
        write_new(path,data);status.set("Certificado P12 guardado. Importe el archivo en VeriFactu360 EDU.")
        messagebox.showinfo("Certificado obtenido","P12 generado. No lo instale en el almacén global de confianza.",parent=root)
    def verify():
        v,raw,ca,crl,cert,state=get_cert()
        messagebox.showinfo("Inspector X.509",f"Estado: {state}\nTitular: {cert.subject.rfc4514_string()}\nEmisor: {cert.issuer.rfc4514_string()}\nSerie: {cert.serial_number}\nVálido hasta: {cert.not_valid_after_utc}\nSHA-256: {cert.fingerprint(hashes.SHA256()).hex().upper()}",parent=root)
    ttk.Label(body,text="Obtención de un certificado educativo",style="Title.TLabel").pack(anchor="w")
    ttk.Button(body,text="Solicitar certificado automáticamente",command=safe(automatic)).pack(fill="x",pady=(12,4))
    ttk.Label(body,text="1. Carpeta de credenciales / generación manual (alternativa)",font=("Segoe UI",11,"bold")).pack(anchor="w",pady=(12,3))
    row=ttk.Frame(body);row.pack(fill="x");ttk.Entry(row,textvariable=folder,state="readonly").pack(side="left",fill="x",expand=True);ttk.Button(row,text="Carpeta…",command=choose).pack(side="left",padx=5);ttk.Button(row,text="Generar CSR",command=safe(generate)).pack(side="left")
    ttk.Label(body,text="2. Solicitud y acreditación de identidad ficticia",font=("Segoe UI",11,"bold")).pack(anchor="w",pady=(12,3))
    row=ttk.Frame(body);row.pack(fill="x")
    for title,path in [("Solicitud manual","/solicitud"),("Acreditación","/acreditacion"),("Emisión","/certificados")]:ttk.Button(row,text=title,command=lambda p=path:open_site(p)).pack(side="left",padx=(0,5))
    ttk.Label(body,text="3. Descarga y copia de seguridad",font=("Segoe UI",11,"bold")).pack(anchor="w",pady=(12,3))
    row=ttk.Frame(body);row.pack(fill="x");ttk.Entry(row,textvariable=sid).pack(side="left",fill="x",expand=True);ttk.Button(row,text="Obtener P12",command=safe(export)).pack(side="left",padx=5)
    ttk.Label(body,text="4. Verificación y gestión del certificado",font=("Segoe UI",11,"bold")).pack(anchor="w",pady=(12,3))
    row=ttk.Frame(body);row.pack(fill="x");ttk.Button(row,text="Verificar certificado",command=safe(verify)).pack(side="left");ttk.Button(row,text="Renovar / revocar",command=lambda:open_site("/certificados")).pack(side="left",padx=5)
    ttk.Label(body,textvariable=status,wraplength=650,foreground="#245d84").pack(anchor="w",pady=15)
    root.mainloop()
if __name__=="__main__":
    os.umask(0o077);launch()
