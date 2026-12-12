"""AEAT360 EDU: receptor local independiente. Protocolo SOAP educativo, no oficial."""
import os, ssl, sqlite3, hashlib, re, ipaddress
from datetime import datetime, timezone, timedelta, date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import calculos
import incidencias
from pathlib import Path
from contextlib import closing
from http.server import HTTPServer, BaseHTTPRequestHandler
from xml.etree import ElementTree as ET
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID

DATA=Path(os.environ.get("EDU_DATA","./datos-edu")).resolve()
SOAP="http://schemas.xmlsoap.org/soap/envelope/"
NS="urn:fp360:aeat:educativo:v1"
ET.register_namespace("soap",SOAP)
ET.register_namespace("edu",NS)
FIELDS=("IDEmisorFactura","NumSerieFactura","FechaExpedicionFactura","TipoFactura","CuotaTotal","ImporteTotal","Huella","FechaHoraHusoGenRegistro")
EXTRA=("Sistema","Base","Impuesto","TipoImpositivo","HuellaRegistro")
MONEY=re.compile(r"-?\d{1,10}\.\d{2}")
RECT=("R1","R2","R3","R4","R5")
RECT_FIELDS=("FacturaRectificada","FechaRectificada","TipoRectificativa","BaseRectificada","CuotaRectificada")
HEX=re.compile(r"[A-F0-9]{64}")
def now(): return datetime.now(timezone.utc)
def db():
    c=sqlite3.connect(DATA/"aeat.sqlite",timeout=10)
    c.row_factory=sqlite3.Row
    return c
def init():
    incidencias.init(DATA)
    if not (DATA/"ca-cert.pem").is_file() or not (DATA/"laboratorio.sqlite").is_file():
        raise RuntimeError("Inicialice primero Certifica360 EDU.")
    with closing(db()) as c,c:
        c.execute("""CREATE TABLE IF NOT EXISTS registros(id INTEGER PRIMARY KEY,empresa TEXT NOT NULL,sistema TEXT NOT NULL,numero TEXT NOT NULL,fecha TEXT NOT NULL,huella TEXT NOT NULL,xml BLOB NOT NULL,recibido TEXT NOT NULL,UNIQUE(empresa,numero,fecha))""")
    with closing(db()) as c,c:
        c.execute("CREATE TABLE IF NOT EXISTS advertencias_edu(empresa TEXT,numero TEXT,fecha TEXT,PRIMARY KEY(empresa,numero,fecha))")
def tls_files():
    kf,cf=DATA/"aeat-server-key.pem",DATA/"aeat-server.pem"
    if not kf.exists() and not cf.exists():
        k=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"AEAT360 EDU servidor local")])
        cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(k.public_key())
              .serial_number(x509.random_serial_number()).not_valid_before(now()-timedelta(minutes=5)).not_valid_after(now()+timedelta(days=365))
              .add_extension(x509.BasicConstraints(ca=False,path_length=None),critical=True)
              .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1")),x509.DNSName("localhost")]),critical=False)
              .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),critical=False).sign(k,hashes.SHA256()))
        with os.fdopen(os.open(kf,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as f: f.write(k.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        with cf.open("xb") as f: f.write(cert.public_bytes(serialization.Encoding.PEM))
    if not kf.is_file() or not cf.is_file(): raise RuntimeError("Identidad TLS incompleta.")
    return kf,cf
def context():
    k,c=tls_files()
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(str(c),str(k))
    ctx.load_verify_locations(cafile=str(DATA/"ca-cert.pem"))
    ctx.verify_mode=ssl.CERT_REQUIRED
    return ctx
def authenticate(peer):
    cert=x509.load_der_x509_certificate(peer)
    ca=x509.load_pem_x509_certificate((DATA/"ca-cert.pem").read_bytes())
    cert.verify_directly_issued_by(ca)
    if not cert.not_valid_before_utc<=now()<=cert.not_valid_after_utc: raise PermissionError("Vigencia")
    with closing(sqlite3.connect(DATA/"laboratorio.sqlite")) as c:
        r=c.execute("SELECT empresa,estado,cert FROM solicitudes WHERE serial=?",(str(cert.serial_number),)).fetchone()
    if not r or r[1]!="Emitido": raise PermissionError("Certificado no activo")
    stored=x509.load_pem_x509_certificate(r[2])
    if stored.fingerprint(hashes.SHA256())!=cert.fingerprint(hashes.SHA256()): raise PermissionError("Certificado no registrado")
    return r[0]
OP_FIELDS=("IDEmisorFactura","NumSerieFactura","FechaExpedicionFactura","Sistema","IDOperacion","Motivo","Huella","FechaHoraHusoGenRegistro","TipoOperacion")
def hash_text(d):
    if "IDOperacion" in d:
        return "&".join(k+"="+d[k] for k in OP_FIELDS+(("DescripcionOperacion","AltaOriginal") if d["TipoOperacion"]=="Subsanacion" else ()))
    return "&".join(k+"="+d[k] for k in FIELDS+(RECT_FIELDS if d["TipoFactura"] in RECT else ())+(("DescripcionOperacion",) if "DescripcionOperacion" in d else ())+(("LineasEDU","ClienteEDU") if "LineasEDU" in d else ()))
def hash_record(d): return hashlib.sha256(hash_text(d).encode("utf-8")).hexdigest().upper()
def envelope(tag,fields):
    root=ET.Element("{"+SOAP+"}Envelope"); body=ET.SubElement(root,"{"+SOAP+"}Body")
    op=ET.SubElement(body,"{"+NS+"}"+tag)
    for k,v in fields.items(): ET.SubElement(op,"{"+NS+"}"+k).text=str(v)
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)
def parse(raw,op="RegistroAlta"):
    text=raw.decode("utf-8")
    if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper(): raise ValueError("DTD no permitida")
    root=ET.fromstring(text)
    if root.tag!="{"+SOAP+"}Envelope" or len(root)!=1 or root[0].tag!="{"+SOAP+"}Body" or len(root[0])!=1: raise ValueError("Sobre SOAP incorrecto")
    tag=root[0][0].tag
    if op=="RegistroAlta" and tag in ("{"+NS+"}RegistroAnulacion","{"+NS+"}RegistroSubsanacion"):op=tag.split("}",1)[1]
    if tag!="{"+NS+"}"+op:raise ValueError("Sobre SOAP incorrecto")
    d={}
    for e in root[0][0]:
        if not e.tag.startswith("{"+NS+"}") or len(e) or e.attrib: raise ValueError("Campo incorrecto")
        k=e.tag.split("}",1)[1]
        if k in d: raise ValueError("Campo repetido")
        d[k]=e.text or ""
    if op=="RegistroAlta" and set(d)!=set(FIELDS+EXTRA+(RECT_FIELDS if d.get("TipoFactura") in RECT else ())+(("DescripcionOperacion",) if "DescripcionOperacion" in d else ())+(("LineasEDU","ClienteEDU") if "LineasEDU" in d else ())): raise ValueError("Campos incorrectos")
    if op in ("RegistroAnulacion","RegistroSubsanacion"):
        expected="Anulacion" if op=="RegistroAnulacion" else "Subsanacion"
        if d.get("TipoOperacion")!=expected or set(d)!=set(OP_FIELDS+("HuellaRegistro",)+(("DescripcionOperacion","AltaOriginal") if expected=="Subsanacion" else ())):raise ValueError("Campos de operación incorrectos")
    return d
def validate(d):
    if "IDOperacion" in d:
        if not re.fullmatch(r"EMP-EDU-[A-Z0-9]{4,16}",d["IDEmisorFactura"]) or not re.fullmatch(r"[A-Z0-9/-]{1,40}",d["NumSerieFactura"]) or not re.fullmatch(r"[A-Z0-9/-]{1,40}",d["Sistema"]) or not re.fullmatch(r"OP-EDU-[A-F0-9]{24}",d["IDOperacion"]):raise ValueError("Identidad de operación")
        date.fromisoformat(d["FechaExpedicionFactura"])
        if datetime.fromisoformat(d["FechaHoraHusoGenRegistro"]).tzinfo is None or not HEX.fullmatch(d["Huella"]):raise ValueError("Fecha o cadena")
        if d["TipoOperacion"] not in ("Anulacion","Subsanacion") or d["Motivo"] not in ("OPERACION_INEXISTENTE","ERROR_TRANSCRIPCION_EDU"):raise ValueError("Motivo")
        if (d["TipoOperacion"]=="Anulacion")!=(d["Motivo"]=="OPERACION_INEXISTENTE"):raise ValueError("Motivo incompatible")
        if d["TipoOperacion"]=="Subsanacion" and (not HEX.fullmatch(d["AltaOriginal"]) or not re.fullmatch(r"[\w .,/-]{1,100}",d["DescripcionOperacion"])):raise ValueError("Subsanación")
        if hash_record(d)!=d["HuellaRegistro"]:raise ValueError("Huella de operación")
        return
    if "DescripcionOperacion" in d and not re.fullmatch(r"[\w .,/-]{1,100}",d["DescripcionOperacion"]):raise ValueError("Descripción")
    if not re.fullmatch(r"EMP-EDU-[A-Z0-9]{4,16}",d["IDEmisorFactura"]): raise ValueError("Emisor")
    for k in ("NumSerieFactura","Sistema"):
        if not re.fullmatch(r"[A-Z0-9/-]{1,40}",d[k]): raise ValueError(k)
    date.fromisoformat(d["FechaExpedicionFactura"])
    t=datetime.fromisoformat(d["FechaHoraHusoGenRegistro"])
    if t.tzinfo is None: raise ValueError("Fecha sin huso")
    if d["TipoFactura"] not in ("F1","F2")+RECT: raise ValueError("Tipo de factura")
    rect=d["TipoFactura"] in RECT
    if rect:
        if d["TipoRectificativa"] not in ("I","S") or not re.fullmatch(r"[A-Z0-9/-]{1,40}",d["FacturaRectificada"]): raise ValueError("Referencia rectificativa")
        date.fromisoformat(d["FechaRectificada"])
        for k in ("BaseRectificada","CuotaRectificada"):
            if not MONEY.fullmatch(d[k]) or Decimal(d[k])<0: raise ValueError(k)
    for k in ("Base","CuotaTotal","ImporteTotal"):
        if not MONEY.fullmatch(d[k]): raise ValueError(k)
    if d["Impuesto"] not in ("IGIC","IVA"): raise ValueError("Impuesto")
    if not re.fullmatch(r"\d{1,2}(\.\d{1,2})?",d["TipoImpositivo"]): raise ValueError("Tipo impositivo")
    rate=Decimal(d["TipoImpositivo"])
    if not Decimal(0)<=rate<=Decimal(30): raise ValueError("Tipo impositivo")
    b,q,i=map(Decimal,(d["Base"],d["CuotaTotal"],d["ImporteTotal"]))
    if b+q!=i: raise ValueError("Importes incoherentes")
    if "LineasEDU" in d:
        if rect or d["TipoImpositivo"]!="0" or not re.fullmatch(r"[\w .,/-]{1,70}",d["ClienteEDU"]):raise ValueError("Desglose educativo incompatible")
        totals=calculos.unpack(d["LineasEDU"],d["Impuesto"])
        if (d["Base"],d["CuotaTotal"],d["ImporteTotal"])!=(totals["base"],totals["cuota"],totals["total"]):raise ValueError("Desglose no coincide")
    elif rect and d["TipoRectificativa"]=="I":
        target=b+Decimal(d["BaseRectificada"]); targetq=q+Decimal(d["CuotaRectificada"])
        if target<0 or (target*rate/100).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)!=targetq: raise ValueError("Diferencias incoherentes")
    elif min(b,q,i)<0 or (b*rate/100).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)!=q: raise ValueError("Importes incoherentes")
    if d["Huella"] and not HEX.fullmatch(d["Huella"]): raise ValueError("Huella anterior")
    if hash_record(d)!=d["HuellaRegistro"]: raise ValueError("Huella incorrecta")
def result(status,code,message): return envelope("Respuesta",{"EstadoRegistro":status,"CodigoEDU":code,"Descripcion":message})
def receive(peer,raw,simulate=False):
    try: empresa=authenticate(peer)
    except Exception: return 403,result("Incorrecto","EDU-AUTH","Certificado no autorizado o revocado")
    try:
        d=parse(raw);validate(d)
    except (ValueError,ET.ParseError,InvalidOperation,UnicodeError) as e:
        return 200,result("Incorrecto","EDU-DATOS",str(e))
    if d["IDEmisorFactura"]!=empresa: return 200,result("Incorrecto","EDU-REP","Certificado de otra empresa")
    scenario=incidencias.consume(DATA,empresa,d["Sistema"],d.get("IDOperacion",d["NumSerieFactura"])) if simulate else None
    if scenario=="indisponible":return 503,result("Incorrecto","EDU-SERVICIO","Indisponibilidad temporal simulada")
    if scenario=="representacion":return 403,result("Incorrecto","EDU-SIM-REP","Autorización insuficiente simulada; sin cambios de permisos")
    if scenario=="rechazo":return 200,result("Incorrecto","EDU-SIM-RECHAZO","Rechazo controlado de laboratorio; no se ha almacenado")
    with closing(db()) as c,c:
        c.execute("BEGIN IMMEDIATE")
        storage_id=d.get("IDOperacion",d["NumSerieFactura"])
        old=c.execute("SELECT xml FROM registros WHERE empresa=? AND numero=? AND fecha=?",(empresa,storage_id,d["FechaExpedicionFactura"])).fetchone()
        if old:
            if parse(old["xml"])==d:
                warning=c.execute("SELECT 1 FROM advertencias_edu WHERE empresa=? AND numero=? AND fecha=?",(empresa,storage_id,d["FechaExpedicionFactura"])).fetchone()
                if warning:return 200,result("AceptadoConErrores","EDU-AVISO","Registro ya recibido con advertencia educativa")
                return 200,result("Correcto","EDU-DUP","Registro ya recibido; reintento idempotente")
            return 200,result("Incorrecto","EDU-CONFLICTO","Identificador ya registrado con otros datos")
        if "IDOperacion" in d:
            original=c.execute("SELECT xml FROM registros WHERE empresa=? AND sistema=? AND numero=? AND fecha=?",(empresa,d["Sistema"],d["NumSerieFactura"],d["FechaExpedicionFactura"])).fetchone()
            if not original:return 200,result("Incorrecto","EDU-OP","Alta original no localizada")
            o=parse(original["xml"])
            if o.get("TipoFactura") not in ("F1","F2"):return 200,result("Incorrecto","EDU-OP","Solo altas ordinarias")
            for prior in c.execute("SELECT xml FROM registros WHERE empresa=? AND sistema=?",(empresa,d["Sistema"])):
                p=parse(prior["xml"])
                if p.get("FacturaRectificada")==d["NumSerieFactura"] or ("IDOperacion" in p and p["NumSerieFactura"]==d["NumSerieFactura"] and p["FechaExpedicionFactura"]==d["FechaExpedicionFactura"] and (p["TipoOperacion"]=="Anulacion" or p["TipoOperacion"]==d["TipoOperacion"])):return 200,result("Incorrecto","EDU-OP","Operación previa incompatible")
            if d["TipoOperacion"]=="Subsanacion" and (d["AltaOriginal"]!=o["HuellaRegistro"] or not o.get("DescripcionOperacion") or d["DescripcionOperacion"]==o["DescripcionOperacion"]):return 200,result("Incorrecto","EDU-OP","Descripción sin cambio o referencia incorrecta")
        if d.get("TipoFactura") in RECT:
            original=c.execute("SELECT xml FROM registros WHERE empresa=? AND sistema=? AND numero=? AND fecha=?",(empresa,d["Sistema"],d["FacturaRectificada"],d["FechaRectificada"])).fetchone()
            if not original:return 200,result("Incorrecto","EDU-RECT","Factura original no localizada")
            o=parse(original["xml"])
            if "LineasEDU" in o or o["TipoFactura"] not in ("F1","F2") or (o["TipoFactura"]=="F2")!=(d["TipoFactura"]=="R5") or any(d[k]!=o[v] for k,v in (("BaseRectificada","Base"),("CuotaRectificada","CuotaTotal"),("Impuesto","Impuesto"),("TipoImpositivo","TipoImpositivo"))):return 200,result("Incorrecto","EDU-RECT","Rectificación incompatible con el original")
            for prior in c.execute("SELECT xml FROM registros WHERE empresa=? AND sistema=?",(empresa,d["Sistema"])):
                p=parse(prior["xml"])
                if p.get("TipoOperacion")=="Anulacion" and p["NumSerieFactura"]==d["FacturaRectificada"]:return 200,result("Incorrecto","EDU-RECT","Original anulado")
                if p.get("FacturaRectificada")==d["FacturaRectificada"] and p.get("FechaRectificada")==d["FechaRectificada"]:return 200,result("Incorrecto","EDU-RECT","Este supuesto admite una sola rectificación por factura")
        last=c.execute("SELECT huella FROM registros WHERE empresa=? AND sistema=? ORDER BY id DESC LIMIT 1",(empresa,d["Sistema"])).fetchone()
        if d["Huella"]!=(last["huella"] if last else ""): return 200,result("Incorrecto","EDU-CADENA","Referencia anterior no coincide")
        c.execute("INSERT INTO registros(empresa,sistema,numero,fecha,huella,xml,recibido) VALUES (?,?,?,?,?,?,?)",(empresa,d["Sistema"],storage_id,d["FechaExpedicionFactura"],d["HuellaRegistro"],raw,now().isoformat()))
        if scenario=="advertencia":
            c.execute("INSERT INTO advertencias_edu VALUES (?,?,?)",(empresa,storage_id,d["FechaExpedicionFactura"]))
    if scenario=="respuesta_perdida":return 0,b""
    if scenario=="advertencia":return 200,result("AceptadoConErrores","EDU-AVISO","Registro almacenado con advertencia educativa simulada")
    return 200,result("Correcto","EDU-OK","Registro de laboratorio aceptado")
class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup();self.connection.settimeout(10)
    def send_xml(self,status,raw):
        self.send_response(status);self.send_header("Content-Type","text/xml; charset=utf-8");self.send_header("Cache-Control","no-store");self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
    def do_POST(self):
        if self.path!="/soap/edu": return self.send_xml(404,result("Incorrecto","EDU-RUTA","Ruta desconocida"))
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=65536: raise ValueError()
        except ValueError: return self.send_xml(400,result("Incorrecto","EDU-TAM","Tamaño inválido"))
        status,raw=receive(self.connection.getpeercert(binary_form=True),self.rfile.read(n),simulate=True)
        if status==0:
            self.close_connection=True
            return
        self.send_xml(status,raw)
    def do_GET(self):
        try: empresa=authenticate(self.connection.getpeercert(binary_form=True))
        except Exception: return self.send_xml(403,result("Incorrecto","EDU-AUTH","Certificado no autorizado"))
        if self.path!="/registros": return self.send_xml(404,result("Incorrecto","EDU-RUTA","Ruta desconocida"))
        import html
        with closing(db()) as c: rows=c.execute("SELECT numero,fecha,huella,recibido FROM registros WHERE empresa=? ORDER BY id DESC",(empresa,)).fetchall()
        table="".join("<tr>"+"".join("<td>"+html.escape(str(v))+"</td>" for v in r)+"</tr>" for r in rows)
        raw=('<!doctype html><html lang="es"><meta charset="utf-8"><title>AEAT360 EDU</title><style>body{font:15px Arial;margin:0;color:#24374a;background:#f4f6f8}header,main{padding:24px}header{background:#173853;color:white}aside{background:#fce8b5;padding:12px;text-align:center;font-weight:bold}table{background:white;border-collapse:collapse;width:100%;table-layout:fixed}td,th{padding:12px;border:1px solid #ccd7e0;overflow-wrap:anywhere}th{background:#e8f0f6}</style><header><h1>AEAT360 EDU</h1>Sede tributaria de simulación</header><aside>SIMULACIÓN EDUCATIVA · SIN VALIDEZ LEGAL</aside><main><p>Inicio / VERI*FACTU / Consulta de registros</p><h2>Registros de '+html.escape(empresa)+'</h2><table><tr><th>Factura</th><th>Fecha</th><th>Huella</th><th>Recepción</th></tr>'+table+'</table></main></html>').encode()
        self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.send_header("Cache-Control","no-store");self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'");self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
def server(port=8766):
    init()
    s=HTTPServer(("127.0.0.1",port),Handler)
    s.socket=context().wrap_socket(s.socket,server_side=True)
    return s
if __name__=="__main__":
    os.umask(0o077)
    with server() as s:
        print("AEAT360 EDU: https://127.0.0.1:8766/soap/edu (TLS mutuo)")
        s.serve_forever()
