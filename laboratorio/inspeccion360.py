"""Inspección educativa de ZIP sin extracción ni acceso al archivo del emisor."""
import json,re,zipfile,hashlib,base64
from io import BytesIO
from flask import request,render_template_string
from cryptography import x509
from cryptography.hazmat.primitives.serialization import Encoding
from cryptography.x509.oid import NameOID
import noverifactu as nv
import firma_avanzada as av

MAX_ZIP=8*1024*1024
MAX_XML=256*1024
NAME=re.compile(r"(factura|evento)/([0-9]{6})\.xml")
STATIC={"LEEME.txt","ca.pem","crl.pem","informe.json","manifiesto.xml"}
def inspect_zip(raw,ca,crl):
    if not 0<len(raw)<=MAX_ZIP:raise ValueError("Tamaño del expediente no admitido")
    with zipfile.ZipFile(BytesIO(raw)) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(infos)>250 or len(set(names))!=len(names) or not STATIC.issubset(names) or any(n not in STATIC and not NAME.fullmatch(n) for n in names):raise ValueError("Estructura ZIP incorrecta")
        if any(i.file_size>MAX_XML or i.flag_bits&1 for i in infos) or sum(i.file_size for i in infos)>MAX_ZIP:raise ValueError("Límites de descompresión excedidos")
        # No se confía en la CA/CRL aportada por el archivo.
        if x509.load_pem_x509_certificate(z.read("ca.pem")).public_bytes(Encoding.DER)!=x509.load_pem_x509_certificate(ca).public_bytes(Encoding.DER):raise ValueError("CA del expediente no reconocida")
        manifest=z.read("manifiesto.xml");root=av.xml_root(manifest)
        if root.tag!="ManifiestoEducativo" or [x.tag for x in root]!=["DatosCanonicos","{"+av.DS+"}Signature"]:raise ValueError("Manifiesto incorrecto")
        if root[0].attrib or len(root[0]):raise ValueError("Datos del manifiesto")
        report=av.verify_xml(manifest,ca,crl)
        d=json.loads(root[0].text)
        if set(d)!={"empresa","sistema","fecha","archivos"} or nv.canonical(d)!=root[0].text or d["sistema"]!=nv.SYSTEM or not isinstance(d["archivos"],dict):raise ValueError("Datos del manifiesto incorrectos")
        e=d["empresa"]
        if not isinstance(e,str) or not re.fullmatch(r"EMP-EDU-[A-Z0-9]{4,16}",e):raise ValueError("Empresa incorrecta")
        certs=root.xpath("./ds:Signature/ds:KeyInfo/ds:X509Data/ds:X509Certificate",namespaces={"ds":av.DS})
        if len(certs)!=1:raise ValueError("Certificado del manifiesto")
        cert=x509.load_der_x509_certificate(base64.b64decode("".join(certs[0].text.split()),validate=True))
        if [a.value for a in cert.subject.get_attributes_for_oid(NameOID.ORGANIZATION_NAME)]!=[e]:raise ValueError("Firmante del manifiesto incompatible")
        inventory=d["archivos"]
        if any(not NAME.fullmatch(n) or not isinstance(h,str) or not re.fullmatch(r"[A-F0-9]{64}",h) for n,h in inventory.items()):raise ValueError("Inventario incorrecto")
        actual=set(names)-STATIC
        missing=sorted(set(inventory)-actual);extra=sorted(actual-set(inventory))
        altered=sorted(n for n in actual&set(inventory) if hashlib.sha256(z.read(n)).hexdigest().upper()!=inventory[n])
        checks=[]
        for kind in nv.KINDS:
            prev=""
            for seq,n in enumerate(sorted(n for n in actual if n.startswith(kind+"/")),1):
                try:
                    xml=z.read(n);r=av.xml_root(xml);h=r.findtext("Huella")
                    _,state,ok=nv.verify({"xml":xml,"huella":h,"seq":int(NAME.fullmatch(n).group(2))},e,kind,seq,prev,ca,crl)
                    checks.append({"archivo":n,"integridad":True,"estado":state,"valida":ok})
                    prev=h
                except Exception:
                    checks.append({"archivo":n,"integridad":False,"estado":"No comprobada","valida":False})
        valid=bool(report["valida"] and not missing and not extra and not altered and all(c["valida"] for c in checks))
        return {"empresa":e,"valida":valid,"manifiesto":report["estado"],"faltantes":missing,"sobrantes":extra,"alterados":altered,"registros":checks}
PAGE="""<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Inspeccion360 EDU</title><style>body{margin:0;background:#f4f6f8;color:#24374a;font:15px/1.5 Arial,sans-serif}header{background:#173853;color:white;padding:22px 5%}header h1{margin:0}.warn{background:#fce8b5;padding:10px;text-align:center;font-weight:bold}main{max-width:950px;margin:20px auto;background:white;border:1px solid #ccd7e0;padding:24px}button{background:#173853;color:white;border:0;padding:10px 16px;margin:12px 0}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:8px;border-bottom:1px solid #dce5ec}th{background:#e8f0f6}.error{color:#a33232}.ok{color:#21764d}body{background:white;color:#24374a}header{background:white;color:#193e65;display:flex;align-items:center;gap:16px;border-bottom:3px solid #176098}header .mark{background:#176098;color:white;font-size:21px;font-weight:bold;padding:12px;border-bottom:4px solid #d5aa45}header h1{font-size:25px}header p{margin:0}.warn{background:#ffedb9;color:#332800;font-size:13px;border-bottom:1px solid #e6ca82}main{min-width:0;max-width:1100px;border-color:#cddbe5;border-radius:2px;box-shadow:none}h2,h3{color:#193e65}h2{font-size:25px;border-bottom:1px solid #d2e0ea;padding-bottom:10px}a{color:#176098}nav{background:#edf1f4;display:flex;flex-wrap:wrap;gap:12px}nav a{margin:0;padding:5px;text-decoration:none}input,select{max-width:100%;border:1px solid #aebdca;border-radius:2px}button{background:#176098;color:white;border:1px solid #176098;border-radius:3px}button:focus-visible,input:focus-visible,select:focus-visible,a:focus-visible{outline:3px solid #d5aa45;outline-offset:2px}table{table-layout:auto;overflow-wrap:anywhere}th{background:#176098;color:white}footer{background:#f1f4f6;border-top:1px solid #cbd6de;color:#40556a;padding:20px;text-align:center;font-size:13px}@media(max-width:750px){main{margin:10px;padding:12px}header{padding:12px}header h1{font-size:21px}table{font-size:12px}td,th{overflow-wrap:anywhere}}</style><header><div class="mark">T360</div><div><h1>Inspeccion360 EDU</h1><p>Sede tributaria educativa · Comprobación independiente de expedientes</p></div></header><div class="warn">SIMULACIÓN EDUCATIVA · SIN VALIDEZ FISCAL</div><main><p><a href="/no-vf">Volver a NO VERI*FACTU</a></p><h2>Importar expediente ZIP</h2><p>El inspector comprueba el contenido recibido y utiliza la CA conocida del laboratorio. No necesita el certificado privado de la empresa ni su base de datos.</p><form method="post" enctype="multipart/form-data"><input type="hidden" name="csrf" value="{{session.csrf}}"><input type="file" name="zip" accept=".zip" required><button>Comprobar expediente</button></form>{% if error %}<p class="error">Expediente no verificable: {{error}}</p>{% endif %}{% if r %}<h2 class="{{'ok' if r.valida else 'error'}}">{{'Comprobación superada' if r.valida else 'Incidencias detectadas'}}</h2><p>Empresa: {{r.empresa}} · Certificado del manifiesto: {{r.manifiesto}}</p><p>Ausentes: {{r.faltantes|join(', ') or 'Ninguno'}}</p><p>Adicionales: {{r.sobrantes|join(', ') or 'Ninguno'}}</p><p>Alterados: {{r.alterados|join(', ') or 'Ninguno'}}</p><table><tr><th>Archivo</th><th>Integridad</th><th>Certificado</th><th>Resultado</th></tr>{% for c in r.registros %}<tr><td>{{c.archivo}}</td><td>{{'Correcta' if c.integridad else 'Error'}}</td><td>{{c.estado}}</td><td>{{'Válido' if c.valida else 'Revisar'}}</td></tr>{% endfor %}</table><p>La verificación no acredita que el emisor hubiera conservado todos los registros antes de exportar, ni la validez jurídica histórica.</p>{% endif %}</main><footer>Administración360 EDU · Expedientes ficticios · No afiliado a la AEAT</footer></html>"""
def register(f):
    @f.app.route("/inspeccion",methods=["GET","POST"])
    def inspector():
        r=None;error=None
        if request.method=="POST":
            try:
                raw=request.files["zip"].stream.read(MAX_ZIP+1)
                ca,crl=nv.trust(f.DATA)
                r=inspect_zip(raw,ca,crl)
            except Exception:
                error="Revise el ZIP, su manifiesto, las firmas y la disponibilidad de Certifica360."
        return render_template_string(PAGE,r=r,error=error)
