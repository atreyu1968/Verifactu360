"""Piloto NO VERI*FACTU local. Formatos EDU, no conformidad reglamentaria."""
import sqlite3,json,hashlib,zipfile,re
from io import BytesIO
from contextlib import closing,contextmanager
from datetime import datetime,timezone
from flask import request,session,abort,redirect,flash,render_template_string,Response
from cryptography import x509
from cryptography.hazmat.primitives.serialization import pkcs12,Encoding
from cryptography.x509.oid import NameOID
from lxml import etree
import base64
import calculos,configurador as cfg,firma_avanzada as av,aeat360 as aeat

SYSTEM="NO-VF-EDU-1"
KINDS=("factura","evento")
def stamp():return datetime.now(timezone.utc).isoformat()
def canonical(d):return json.dumps(d,sort_keys=True,ensure_ascii=True,separators=(",",":"))
def digest(d):return hashlib.sha256(canonical(d).encode()).hexdigest().upper()
@contextmanager
def tx(data):
    with closing(sqlite3.connect(data/"noverifactu.sqlite",timeout=10)) as c,c:
        c.row_factory=sqlite3.Row
        yield c
def init(data):
    with tx(data) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS archivo(empresa TEXT NOT NULL,clase TEXT NOT NULL,seq INTEGER NOT NULL,huella TEXT NOT NULL,xml BLOB NOT NULL,PRIMARY KEY(empresa,clase,seq))""")
def trust(data):
    ca=(data/"ca-cert.pem").read_bytes()
    remote=cfg.local_get("/ca.pem")
    if x509.load_pem_x509_certificate(ca).public_bytes(Encoding.DER)!=x509.load_pem_x509_certificate(remote).public_bytes(Encoding.DER):raise ValueError("CA no coincide")
    return ca,cfg.local_get("/crl.pem")
def credentials(f):
    if not f.credential:raise ValueError("Importe P12 educativo")
    bundle,pw,e,_=f.credential
    _,cert,_=pkcs12.load_key_and_certificates(bundle,pw)
    if aeat.authenticate(cert.public_bytes(Encoding.DER))!=e:raise ValueError("Empresa no autorizada")
    ca,crl=trust(f.DATA)
    return e,bundle,pw,ca,crl
def append(c,e,kind,payload,bundle,pw,ca,crl):
    if kind not in KINDS:raise ValueError("Clase")
    last=c.execute("SELECT seq,huella FROM archivo WHERE empresa=? AND clase=? ORDER BY seq DESC LIMIT 1",(e,kind)).fetchone()
    n=last["seq"]+1 if last else 1
    d={"empresa":e,"sistema":SYSTEM,"clase":kind,"seq":n,"fecha":stamp(),"anterior":last["huella"] if last else "","datos":payload}
    h=digest(d)
    root=etree.Element("RegistroEducativo");etree.SubElement(root,"DatosCanonicos").text=canonical(d);etree.SubElement(root,"Huella").text=h
    signed=av.sign_xml(etree.tostring(root),bundle,pw,ca,crl)
    c.execute("INSERT INTO archivo VALUES (?,?,?,?,?)",(e,kind,n,h,signed))
    return n
def issue(f,client,base,rate):
    if client not in f.CLIENTS:raise ValueError("Cliente ficticio")
    with f.LOCK:
        e,bundle,pw,ca,crl=credentials(f)
        name,territory=f.empresa_info(e);tax="IGIC" if territory=="Canarias" else "IVA"
        lines=[{"concepto":"Servicios administrativos","cantidad":"1","precio":base,"descuento":"0","tipo":rate}]
        totals=calculos.calculate(lines,tax)
        with tx(f.DATA) as c:
            c.execute("BEGIN IMMEDIATE")
            n=append(c,e,"factura",{"emisor":name,"cliente":f.CLIENTS[client],"impuesto":tax,"lineas":lines,"totales":totals},bundle,pw,ca,crl)
            append(c,e,"evento",{"tipo":"EXPEDICION","referencia":f"N-EDU-{n:06d}"},bundle,pw,ca,crl)
        return n
def verify(row,e,kind,seq,previous,ca,crl):
    raw=row["xml"]
    root=av.xml_root(raw)
    if root.tag!="RegistroEducativo" or [x.tag for x in root]!=["DatosCanonicos","Huella","{"+av.DS+"}Signature"]:raise ValueError("Estructura")
    if root[0].attrib or root[1].attrib or len(root[0]) or len(root[1]):raise ValueError("Estructura de datos")
    d=json.loads(root[0].text)
    if set(d)!={"empresa","sistema","clase","seq","fecha","anterior","datos"} or canonical(d)!=root[0].text:raise ValueError("Datos canónicos")
    if (d["empresa"],d["sistema"],d["clase"],d["seq"],d["anterior"])!=(e,SYSTEM,kind,seq,previous):raise ValueError("Cadena o identidad")
    if digest(d)!=row["huella"] or root[1].text!=row["huella"] or row["seq"]!=seq:raise ValueError("Huella")
    certs=root.xpath("./ds:Signature/ds:KeyInfo/ds:X509Data/ds:X509Certificate",namespaces={"ds":av.DS})
    if len(certs)!=1:raise ValueError("Certificado")
    cert=x509.load_der_x509_certificate(base64.b64decode("".join(certs[0].text.split()),validate=True))
    if [a.value for a in cert.subject.get_attributes_for_oid(NameOID.ORGANIZATION_NAME)]!=[e]:raise ValueError("Firmante de otra empresa")
    result=av.verify_xml(raw,ca,crl)
    if not result["integridad"]:raise ValueError("Firma")
    if kind=="factura":
        p=d["datos"]
        if calculos.calculate(p["lineas"],p["impuesto"])!=p["totales"]:raise ValueError("Importes")
    return d,result["estado"],result["valida"]
def inspect(c,e,ca,crl):
    checks=[]
    for kind in KINDS:
        prev=""
        for seq,row in enumerate(c.execute("SELECT * FROM archivo WHERE empresa=? AND clase=? ORDER BY seq",(e,kind)),1):
            try:
                d,state,ok=verify(row,e,kind,seq,prev,ca,crl)
                checks.append({"clase":kind,"seq":row["seq"],"integridad":True,"vigencia":state,"valida":ok})
            except Exception:
                checks.append({"clase":kind,"seq":row["seq"],"integridad":False,"vigencia":"No comprobada","valida":False})
            prev=row["huella"]
    return checks
def audit(f):
    with f.LOCK:
        e,bundle,pw,ca,crl=credentials(f)
        with tx(f.DATA) as c:
            c.execute("BEGIN IMMEDIATE")
            checks=inspect(c,e,ca,crl)
            append(c,e,"evento",{"tipo":"AUDITORIA","registros":len(checks),"fallos":sum(not r["valida"] for r in checks)},bundle,pw,ca,crl)
        return checks
def export(f):
    with f.LOCK:
        e,bundle,pw,ca,crl=credentials(f)
        with tx(f.DATA) as c:
            c.execute("BEGIN IMMEDIATE")
            append(c,e,"evento",{"tipo":"EXPORTACION"},bundle,pw,ca,crl)
            checks=inspect(c,e,ca,crl)
            rows=c.execute("SELECT * FROM archivo WHERE empresa=? ORDER BY clase,seq",(e,)).fetchall()
            out=BytesIO()
            with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
                z.writestr("LEEME.txt","SIMULACION EDUCATIVA. XML y huellas propios. Sin validez fiscal. CA y CRL son públicas. No contiene claves privadas.")
                z.writestr("ca.pem",ca);z.writestr("crl.pem",crl)
                z.writestr("informe.json",canonical({"empresa":e,"sistema":SYSTEM,"fecha":stamp(),"comprobaciones":checks}))
                inventory={}
                for r in rows:
                    name=f"{r['clase']}/{r['seq']:06d}.xml"
                    z.writestr(name,r["xml"]);inventory[name]=hashlib.sha256(r["xml"]).hexdigest().upper()
                manifest=etree.Element("ManifiestoEducativo")
                etree.SubElement(manifest,"DatosCanonicos").text=canonical({"empresa":e,"sistema":SYSTEM,"fecha":stamp(),"archivos":inventory})
                z.writestr("manifiesto.xml",av.sign_xml(etree.tostring(manifest),bundle,pw,ca,crl))
            return out.getvalue()
PAGE="""<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>NO VERI*FACTU EDU</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f6f8;color:#24374a;font:15px/1.5 Arial,sans-serif}header{background:#23534f;color:white;padding:22px 5%}header h1{margin:0}.warn{background:#fce8b5;padding:10px;text-align:center;font-weight:bold}nav{background:white;padding:12px 5%;border-bottom:1px solid #ccd7e0}a{color:#23534f}main{max-width:1100px;margin:20px auto;background:white;border:1px solid #ccd7e0;padding:24px}label{display:block;font-weight:bold;margin:10px 0}input,select{width:100%;display:block;padding:9px;font:inherit;border:1px solid #9aafbf}button{background:#23534f;color:white;padding:10px 16px;border:0;border-radius:4px;font:inherit;margin:8px 0}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:9px;border-bottom:1px solid #dce5ec;overflow-wrap:anywhere}th{background:#e8f0f6}.info{background:#edf5fa;padding:12px;margin:12px 0}footer{text-align:center;padding:20px}
body{background:white;color:#24374a}header{background:#102e47;color:white;display:flex;align-items:center;gap:16px;border-bottom:3px solid #176098}header .mark{background:#087b8c;color:white;font-size:21px;font-weight:bold;padding:12px;border-bottom:4px solid #d5aa45}header h1{font-size:25px}header p{margin:0}.warn{background:#ffedb9;color:#332800;font-size:13px;border-bottom:1px solid #e6ca82}main{min-width:0;max-width:1100px;border-color:#cddbe5;border-radius:2px;box-shadow:none}h2,h3{color:#193e65}h2{font-size:25px;border-bottom:1px solid #d2e0ea;padding-bottom:10px}a{color:#176098}nav{background:#edf1f4;display:flex;flex-wrap:wrap;gap:12px}nav a{margin:0;padding:5px;text-decoration:none}input,select{max-width:100%;border:1px solid #aebdca;border-radius:2px}button{background:#087b8c;color:white;border:1px solid #087b8c;border-radius:3px}button:focus-visible,input:focus-visible,select:focus-visible,a:focus-visible{outline:3px solid #d5aa45;outline-offset:2px}table{table-layout:auto;overflow-wrap:anywhere}th{background:#23534f;color:white}footer{background:#f1f4f6;border-top:1px solid #cbd6de;color:#40556a;padding:20px;text-align:center;font-size:13px}@media(max-width:750px){main{margin:10px;padding:12px}header{padding:12px}header h1{font-size:21px}table{font-size:12px}td,th{overflow-wrap:anywhere}}</style><header><div class="mark">V360</div><div><h1>NO VERI*FACTU EDU</h1><p>VeriFactu360 empresarial · Archivo local firmado</p></div></header><div class="warn">SIMULACIÓN EDUCATIVA · SIN VALIDEZ FISCAL · SIN REMISIÓN AUTOMÁTICA</div><nav><a href="/erp">Volver a VERI*FACTU EDU</a> · <a href="/no-vf">Archivo NO VERI*FACTU</a></nav><main><h2>Conservación local y control de integridad</h2>{% for msg in get_flashed_messages() %}<div class="info">{{msg}}</div>{% endfor %}{% if not empresa %}<p>Importe primero el <a href="/erp/certificado">certificado educativo</a>.</p>{% else %}<p>Empresa: {{empresa}} · {{tax}} · Sistema NO-VF-EDU-1</p><div class="info">Serie N-EDU independiente. Los registros y eventos se firman en XAdES y no entran en la cola de remisión. Formato educativo propio.</div><h3>Expedir factura de práctica</h3><form method="post" action="/no-vf/expedir"><input type="hidden" name="csrf" value="{{session.csrf}}"><label>Cliente ficticio<select name="client">{% for k,v in clients.items() %}<option value="{{k}}">{{v}}</option>{% endfor %}</select></label><label>Base (€)<input name="base" type="number" step=".01" min="0" value="1000.00" required></label><label>{{tax}}<select name="rate">{% for v in rates %}<option {{'selected' if v==default else ''}}>{{v}}</option>{% endfor %}</select></label><button>Expedir y firmar registro local</button></form><h3>Archivo de registros y eventos</h3><table><tr><th>Clase</th><th>Referencia</th><th>Huella</th><th>XML firmado</th></tr>{% for r in rows %}<tr><td>{{r.clase}}</td><td>{{'N-EDU-' if r.clase=='factura' else 'EV-EDU-'}}{{'%06d'|format(r.seq)}}</td><td>{{r.huella}}</td><td><a href="/no-vf/xml/{{r.clase}}/{{r.seq}}">Descargar</a></td></tr>{% endfor %}</table><form method="post" action="/no-vf/auditar"><input type="hidden" name="csrf" value="{{session.csrf}}"><button>Comprobar archivo</button></form><form method="post" action="/no-vf/exportar"><input type="hidden" name="csrf" value="{{session.csrf}}"><button>Exportar expediente de inspección (ZIP)</button></form>{% if checks is defined %}<h3>Resultado de comprobación</h3><table><tr><th>Clase</th><th>Secuencia</th><th>Integridad</th><th>Certificado</th><th>Resultado actual</th></tr>{% for r in checks %}<tr><td>{{r.clase}}</td><td>{{r.seq}}</td><td>{{'Correcta' if r.integridad else 'Error'}}</td><td>{{r.vigencia}}</td><td>{{'Válido' if r.valida else 'Revisar'}}</td></tr>{% endfor %}</table>{% endif %}{% endif %}</main><footer>Administración360 EDU · Piloto local</footer></html>"""
def register(f):
    app=f.app
    def render(**kw):
        with f.LOCK:
            e=f.credential[2] if f.credential else None
            tax="IGIC" if not e or f.empresa_info(e)[1]=="Canarias" else "IVA"
            with tx(f.DATA) as c:rows=c.execute("SELECT clase,seq,huella FROM archivo WHERE empresa=? ORDER BY clase,seq DESC",(e,)).fetchall()
            return render_template_string(PAGE,empresa=e,tax=tax,rates=calculos.RATES[tax],default="7" if tax=="IGIC" else "21",clients=f.CLIENTS,rows=rows,**kw)
    @app.get("/no-vf")
    def nv_home():return render()
    @app.post("/no-vf/expedir")
    def nv_issue():
        try:issue(f,*[request.form.get(k,"") for k in ("client","base","rate")]);flash("Registro firmado y conservado localmente.")
        except Exception:flash("No se pudo expedir. Revise certificado, CA, CRL y datos.")
        return redirect("/no-vf")
    @app.post("/no-vf/auditar")
    def nv_audit():
        try:return render(checks=audit(f))
        except Exception:flash("No se pudo completar la comprobación.");return redirect("/no-vf")
    @app.post("/no-vf/exportar")
    def nv_export():
        try:raw=export(f)
        except Exception:abort(409,"No se pudo exportar")
        return Response(raw,mimetype="application/zip",headers={"Content-Disposition":"attachment; filename=inspeccion-EDU.zip"})
    @app.get("/no-vf/xml/<kind>/<int:seq>")
    def nv_xml(kind,seq):
        with f.LOCK:
            if not f.credential or kind not in KINDS:abort(403)
            with tx(f.DATA) as c:r=c.execute("SELECT xml FROM archivo WHERE empresa=? AND clase=? AND seq=?",(f.credential[2],kind,seq)).fetchone()
            if not r:abort(404)
            return Response(r["xml"],mimetype="application/xml",headers={"Content-Disposition":f"attachment; filename={kind}-{seq:06d}-EDU.xml"})
