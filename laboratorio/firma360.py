"""Firma360 EDU: CMS separado de perfil limitado. No es PAdES, XAdES ni firma cualificada."""
import os
from pathlib import Path
from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa,padding
from cryptography.hazmat.primitives.serialization import pkcs7,pkcs12
from asn1crypto import cms
import configurador as cfg
import firma_avanzada as avanzada

MAX_DOC=20*1024*1024
MAX_SIG=256*1024
def read_file(path,limit):
    with open(path,"rb") as f:data=f.read(limit+1)
    if not data or len(data)>limit:raise ValueError("Archivo vacío o superior al límite del laboratorio.")
    return data
def sign_document(document,p12,password,ca_raw,crl_raw):
    if not 0<len(document)<=MAX_DOC or not 0<len(p12)<=MAX_SIG:raise ValueError("Tamaño no admitido.")
    key,cert,_=pkcs12.load_key_and_certificates(p12,password)
    if not isinstance(key,rsa.RSAPrivateKey) or not cert or key.key_size<2048:raise ValueError("Se necesita un P12 educativo RSA.")
    _,_,status=cfg.inspect_cert(cert.public_bytes(serialization.Encoding.PEM),ca_raw,crl_raw)
    if status!="Vigente":raise ValueError("Certificado "+status.lower())
    if not cert.extensions.get_extension_for_class(x509.KeyUsage).value.digital_signature:raise ValueError("Uso de firma no permitido.")
    return (pkcs7.PKCS7SignatureBuilder().set_data(document).add_signer(cert,key,hashes.SHA256())
            .sign(serialization.Encoding.DER,[pkcs7.PKCS7Options.DetachedSignature,pkcs7.PKCS7Options.Binary,pkcs7.PKCS7Options.NoAttributes]))
def verify_document(document,signature,ca_raw,crl_raw):
    if not 0<len(document)<=MAX_DOC or not 0<len(signature)<=MAX_SIG:raise ValueError("Tamaño no admitido.")
    # Only the deliberately restricted CMS profile produced by this application.
    envelope=cms.ContentInfo.load(signature,strict=True)
    if envelope["content_type"].native!="signed_data":raise ValueError("No es CMS SignedData.")
    sd=envelope["content"];content=sd["encap_content_info"]
    if content["content_type"].native!="data" or content["content"].native is not None:raise ValueError("Se requiere firma separada.")
    if len(sd["signer_infos"])!=1 or len(sd["certificates"])!=1 or {a["algorithm"].native for a in sd["digest_algorithms"]}!={"sha256"}:raise ValueError("Perfil CMS no admitido.")
    signer=sd["signer_infos"][0]
    if signer["signed_attrs"].native is not None or signer["unsigned_attrs"].native is not None:raise ValueError("Atributos CMS fuera del perfil educativo.")
    if signer["digest_algorithm"]["algorithm"].native!="sha256" or signer["signature_algorithm"]["algorithm"].native not in ("rsassa_pkcs1v15","sha256_rsa"):raise ValueError("Algoritmo no admitido.")
    choice=sd["certificates"][0]
    if choice.name!="certificate" or signer["sid"].name!="issuer_and_serial_number":raise ValueError("Identificador de firma no admitido.")
    embedded=choice.chosen;sid=signer["sid"].chosen
    if sid["serial_number"].native!=embedded.serial_number or sid["issuer"].dump()!=embedded.issuer.dump():raise ValueError("Identidad del firmante incoherente.")
    cert=x509.load_der_x509_certificate(embedded.dump());key=cert.public_key()
    if not isinstance(key,rsa.RSAPublicKey) or key.key_size<2048:raise ValueError("Clave pública no admitida.")
    try:key.verify(signer["signature"].native,document,padding.PKCS1v15(),hashes.SHA256());integrity=True
    except InvalidSignature:integrity=False
    trust=False;status="No verificable"
    try:
        _,_,status=cfg.inspect_cert(cert.public_bytes(serialization.Encoding.PEM),ca_raw,crl_raw)
        trust=cert.extensions.get_extension_for_class(x509.KeyUsage).value.digital_signature
    except Exception:pass
    digest=hashes.Hash(hashes.SHA256());digest.update(document)
    return {"integridad":integrity,"confianza":trust,"estado":status,"valida":integrity and trust and status=="Vigente","titular":cert.subject.rfc4514_string(),"emisor":cert.issuer.rfc4514_string(),"serie":str(cert.serial_number),"huella_documento":digest.finalize().hex().upper()}
def launch():
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox,simpledialog
    root=tk.Tk();root.title("Firma360 EDU · Firma electrónica");root.geometry("850x670");root.minsize(690,570)
    ttk.Style(root).configure("TButton",padding=8)
    head=tk.Frame(root,bg="#245d84",padx=20,pady=16);head.pack(fill="x")
    tk.Label(head,text="Firma360 EDU",font=("Segoe UI",24,"bold"),fg="white",bg="#245d84").pack(anchor="w")
    tk.Label(head,text="Firma y verificación de documentos",fg="white",bg="#245d84",font=("Segoe UI",12)).pack(anchor="w")
    tk.Label(root,text="SIMULACIÓN EDUCATIVA · SOLO DOCUMENTOS FICTICIOS · SIN VALIDEZ LEGAL",bg="#fce8b5",fg="#654500",pady=8,wraplength=650).pack(fill="x")
    body=ttk.Frame(root,padding=18);body.pack(fill="both",expand=True)
    doc=tk.StringVar();p12=tk.StringVar();sig=tk.StringVar();mode=tk.StringVar(value="CMS separado (.p7s)")
    ttk.Label(body,text="Formato de firma",font=("Segoe UI",11,"bold")).pack(anchor="w")
    ttk.Combobox(body,textvariable=mode,state="readonly",values=("CMS separado (.p7s)","PDF incrustado (PAdES)","XML incrustado (XAdES)")).pack(fill="x")
    def choose(var,types):
        path=filedialog.askopenfilename(parent=root,filetypes=types)
        if path:var.set(path)
    def field(title,var,types):
        ttk.Label(body,text=title,font=("Segoe UI",11,"bold")).pack(anchor="w",pady=(9,2))
        row=ttk.Frame(body);row.pack(fill="x")
        ttk.Entry(row,textvariable=var,state="readonly").pack(side="left",fill="x",expand=True)
        ttk.Button(row,text="Seleccionar…",command=lambda:choose(var,types)).pack(side="left",padx=5)
    field("Documento original (PDF, XML u otro archivo)",doc,[("Todos los archivos","*")])
    field("Certificado educativo P12 (solo para firmar)",p12,[("PKCS#12","*.p12 *.pfx")])
    field("Firma separada CMS (para verificar)",sig,[("Firma CMS","*.p7s")])
    result=tk.Text(body,height=10,wrap="word",state="disabled",font=("Segoe UI",10));result.pack(side="bottom",fill="both",expand=True,pady=(12,0))
    def display(text):
        result.configure(state="normal");result.delete("1.0","end");result.insert("1.0",text);result.configure(state="disabled")
    def safe(fn):
        def run():
            try:fn()
            except Exception as e:messagebox.showerror("Firma360 EDU",str(e),parent=root)
        return run
    def sign():
        data=read_file(doc.get(),MAX_DOC);bundle=read_file(p12.get(),MAX_SIG)
        password=simpledialog.askstring("Certificado educativo","Contraseña P12:",show="*",parent=root)
        if password is None:return
        ca=cfg.trusted_ca();crl=cfg.local_get("/crl.pem")
        selected=mode.get()
        if selected.startswith("PDF"):
            raw=avanzada.sign_pdf(data,bundle,password.encode(),ca,crl);ext=".pdf"
        elif selected.startswith("XML"):
            raw=avanzada.sign_xml(data,bundle,password.encode(),ca,crl);ext=".xml"
        else:
            raw=sign_document(data,bundle,password.encode(),ca,crl);ext=".p7s"
        path=filedialog.asksaveasfilename(parent=root,defaultextension=ext,initialfile=Path(doc.get()).name+".p7s" if ext==".p7s" else Path(doc.get()).stem+"-firmado-EDU"+ext,filetypes=[("Archivo firmado","*"+ext)])
        if not path:return
        cfg.write_new(path,raw)
        if ext==".p7s":sig.set(path)
        else:doc.set(path)
        display("Archivo firmado guardado. El original no se sobrescribe.\n"+path+"\n"+("Conserve juntos el original y la firma." if ext==".p7s" else "La firma está dentro del nuevo documento.")+" Pulse Verificar firma.")
    def verify():
        data=read_file(doc.get(),MAX_DOC)
        ca=cfg.trusted_ca();crl=cfg.local_get("/crl.pem")
        selected=mode.get()
        if not selected.startswith("CMS"):
            r=avanzada.verify_pdf(data,ca,crl) if selected.startswith("PDF") else avanzada.verify_xml(data,ca,crl)
            display(("VÁLIDA EN EL LABORATORIO" if r["valida"] else "NO VÁLIDA EN EL LABORATORIO")+"\nIntegridad: "+str(r["integridad"])+"\nCobertura completa: "+str(r["cobertura_completa"])+"\nEstado actual: "+r["estado"]+"\nTitular: "+r["titular"]+"\nSin sello de tiempo de confianza.")
            return
        raw=read_file(sig.get(),MAX_SIG)
        r=verify_document(data,raw,ca,crl)
        display(("VÁLIDA EN EL LABORATORIO" if r["valida"] else "NO VÁLIDA EN EL LABORATORIO")+"\nIntegridad: "+("Correcta" if r["integridad"] else "Incorrecta")+"\nConfianza: "+("CA educativa" if r["confianza"] else "No comprobada")+"\nEstado actual: "+r["estado"]+"\nTitular: "+r["titular"]+"\nEmisor: "+r["emisor"]+"\nSerie: "+r["serie"]+"\nSHA-256 documento: "+r["huella_documento"]+"\nNo incluye sello de tiempo de confianza.")
    row=ttk.Frame(body);row.pack(fill="x",pady=(12,0))
    ttk.Button(row,text="Firmar documento",command=safe(sign)).pack(side="left",padx=(0,8))
    ttk.Button(row,text="Verificar firma",command=safe(verify)).pack(side="left")
    root.mainloop()
if __name__=="__main__":
    os.umask(0o077);launch()
