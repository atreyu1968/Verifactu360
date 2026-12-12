"""Piloto local de Certifica360 EDU. No es una autoridad pública ni un servicio multiusuario."""
import os, sqlite3, secrets, hmac, re, sys
from pathlib import Path
from datetime import datetime, timezone, timedelta
from contextlib import closing, contextmanager
from flask import Flask, request, abort, redirect, url_for, render_template_string, Response, flash, session, jsonify
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, ec
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID

app = Flask(__name__)
app.config.update(SESSION_COOKIE_NAME="certifica360_session",SECRET_KEY=secrets.token_hex(32), MAX_CONTENT_LENGTH=64*1024,
                  SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Strict",
                  TRUSTED_HOSTS=["localhost","127.0.0.1"])
DATA=Path(os.environ.get("EDU_DATA","./datos-edu")).resolve()
TYPES={"persona":"Persona física","representante":"Representante","sello":"Sello electrónico"}
def now(): return datetime.now(timezone.utc)
def db():
    c=sqlite3.connect(DATA/"laboratorio.sqlite",timeout=10)
    c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c
@contextmanager
def tx():
    with closing(db()) as c:
        with c:
            yield c
def init():
    DATA.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tx() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS empresas(id TEXT PRIMARY KEY, nombre TEXT NOT NULL, territorio TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS solicitudes(id TEXT PRIMARY KEY, empresa TEXT NOT NULL REFERENCES empresas(id), tipo TEXT NOT NULL, csr BLOB NOT NULL, estado TEXT NOT NULL, serial TEXT UNIQUE, cert BLOB, revocado TEXT, creado TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS eventos(id INTEGER PRIMARY KEY, fecha TEXT NOT NULL, accion TEXT NOT NULL, objeto TEXT NOT NULL);
        """)
        if "renueva" not in {r[1] for r in c.execute("PRAGMA table_info(solicitudes)")}:c.execute("ALTER TABLE solicitudes ADD COLUMN renueva TEXT REFERENCES solicitudes(id)")
        c.execute("INSERT OR IGNORE INTO empresas VALUES ('EMP-EDU-0001','Atlántico Gestión EDU, S.L.','Canarias')")
def audit(c,accion,objeto):
    c.execute("INSERT INTO eventos(fecha,accion,objeto) VALUES (?,?,?)",(now().isoformat(),accion,objeto))
def ca_password():
    pw=os.environ.get("EDU_CA_PASSWORD","")
    if len(pw)<12: raise RuntimeError("Defina EDU_CA_PASSWORD con al menos 12 caracteres de laboratorio.")
    return pw.encode()
def ca():
    keyfile,certfile=DATA/"ca-key.pem",DATA/"ca-cert.pem"
    pw=ca_password()
    if not keyfile.exists() and not certfile.exists():
        key=rsa.generate_private_key(public_exponent=65537,key_size=3072)
        name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"Certifica360 EDU - CA privada de laboratorio"),
                        x509.NameAttribute(NameOID.ORGANIZATION_NAME,"Administracion360 EDU - SIN VALIDEZ LEGAL")])
        cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
              .serial_number(x509.random_serial_number()).not_valid_before(now()-timedelta(minutes=5))
              .not_valid_after(now()+timedelta(days=3650))
              .add_extension(x509.BasicConstraints(ca=True,path_length=0),critical=True)
              .add_extension(x509.KeyUsage(False,False,False,False,False,True,True,False,False),critical=True)
              .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()),critical=False)
              .sign(key,hashes.SHA256()))
        fd=os.open(keyfile,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"wb") as f: f.write(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(pw)))
        with certfile.open("xb") as f: f.write(cert.public_bytes(serialization.Encoding.PEM))
    if not keyfile.exists() or not certfile.exists(): raise RuntimeError("CA incompleta. Recuperar copia; no regenerar automáticamente.")
    key=serialization.load_pem_private_key(keyfile.read_bytes(),password=pw)
    cert=x509.load_pem_x509_certificate(certfile.read_bytes())
    if key.public_key().public_numbers()!=cert.public_key().public_numbers(): raise RuntimeError("CA inconsistente.")
    return key,cert
def issue(c,row):
    key,issuer=ca()
    csr=x509.load_pem_x509_csr(row["csr"])
    if not csr.is_signature_valid: raise ValueError("CSR no válida")
    serial=x509.random_serial_number()
    subject=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"Titular EDU "+row["id"]),
                       x509.NameAttribute(NameOID.ORGANIZATION_NAME,row["empresa"]),
                       x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME,TYPES[row["tipo"]]+" - SOLO EDU")])
    cert=(x509.CertificateBuilder().subject_name(subject).issuer_name(issuer.subject).public_key(csr.public_key())
          .serial_number(serial).not_valid_before(now()-timedelta(minutes=1))
          .not_valid_after(min(now()+timedelta(days=90),issuer.not_valid_after_utc))
          .add_extension(x509.BasicConstraints(ca=False,path_length=None),critical=True)
          .add_extension(x509.KeyUsage(True,False,False,False,False,False,False,False,False),critical=True)
          .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH]),critical=False)
          .add_extension(x509.SubjectKeyIdentifier.from_public_key(csr.public_key()),critical=False)
          .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(key.public_key()),critical=False)
          .sign(key,hashes.SHA256()))
    c.execute("UPDATE solicitudes SET estado='Emitido', serial=?, cert=? WHERE id=?",(str(serial),cert.public_bytes(serialization.Encoding.PEM),row["id"]))
    audit(c,"EMISION",row["id"])
    return cert
def getrow(c,sid):
    row=c.execute("SELECT * FROM solicitudes WHERE id=?",(sid,)).fetchone()
    if not row: abort(404)
    return row
@app.before_request
def csrf():
    if "csrf" not in session: session["csrf"]=secrets.token_urlsafe(32)
    if request.method=="POST" and not hmac.compare_digest(session["csrf"],request.form.get("csrf","")): abort(403,"La sesión del formulario ha caducado. Vuelva a abrir el formulario desde el menú y repita la operación; no se ha guardado.")
@app.after_request
def headers(r):
    r.headers["Cache-Control"]="no-store"
    r.headers["X-Content-Type-Options"]="nosniff"
    r.headers["Content-Security-Policy"]="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    return r
PAGE="""<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Certifica360 EDU</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f6f8;color:#24374a;font:15px/1.6 Arial,sans-serif}header{background:white;padding:22px 5%;border-bottom:1px solid #d5dce2}header h1{margin:0;color:#245d84;font-size:26px}header p{margin:0}.warn{background:#fce8b5;padding:9px;text-align:center;font-weight:bold}nav{background:#245d84;color:white;padding:12px 5%}nav a{color:white;margin-right:22px}main{max-width:1180px;margin:auto;padding:20px;display:grid;grid-template-columns:235px 1fr;gap:22px}aside,article{background:white;border:1px solid #d5dce2;padding:20px;align-self:start}aside a{display:block;color:#245d84;padding:9px 0;border-bottom:1px solid #ddd}h2,h3{color:#245d84}h2{margin-top:0}label{display:block;font-weight:bold;margin:12px 0}input,select{display:block;width:100%;padding:9px;font:inherit;border:1px solid #9aafbf}button,.button{background:#245d84;color:white;border:0;border-radius:3px;padding:9px 14px;font:inherit;cursor:pointer;text-decoration:none;display:inline-block}table{border-collapse:collapse;width:100%}td,th{padding:9px;border-bottom:1px solid #dce5ec;text-align:left}th{background:#e8f0f6}.info{background:#edf5fa;border-left:4px solid #337ca5;padding:12px;margin:12px 0}code{overflow-wrap:anywhere}footer{text-align:center;padding:20px;color:#526675}@media(max-width:750px){main{grid-template-columns:1fr}table{font-size:12px}}
/* Sede de certificación: navegación lateral, trámites numerados y cabecera institucional propia. */
body{background:#fff;color:#303942;font-size:15px}header{max-width:1260px;margin:auto;padding:20px 30px;border:0;display:flex;align-items:center;gap:20px}header h1{font-size:30px;color:#213e68;letter-spacing:-.7px}header p{font-size:13px;color:#4b5663}.brandmark{background:#213e68;color:white;font-size:24px;font-weight:bold;padding:10px 15px;border-bottom:4px solid #d5aa45}.warn{background:#ffe9ad;color:#302600;font-size:13px;border-bottom:1px solid #d5aa45}nav{background:#213e68;padding:0 max(calc((100vw - 1200px)/2),20px);display:flex;flex-wrap:wrap;gap:0}nav a{margin:0;padding:13px 15px;text-decoration:none;border-right:1px solid #ffffff25}nav a:hover,nav a:focus-visible{background:#456389}main{max-width:1200px;padding:24px 20px;grid-template-columns:255px minmax(0,1fr);gap:30px}aside{border:0;border-top:4px solid #244c78;padding:0;background:#f1f3f5}aside b{display:block;padding:13px 16px;color:#213e68;font-size:17px}aside a{padding:10px 16px;border-color:#d6dbe0;text-decoration:none;color:#21476d}aside a:hover,aside a:focus-visible{background:#dce7f1}article{border:0;padding:0;min-width:0}article>small{display:block;color:#697783;margin-bottom:12px}h2{font-size:28px;border-bottom:2px solid #d0dbe5;padding-bottom:10px}h3{font-size:19px}form{background:#f8fafc;padding:16px;border:1px solid #d5dde5;margin-bottom:18px}td form{padding:6px;border:0;margin:0}input,select{max-width:650px;background:white;border-radius:2px}button,.button{background:#21476d}button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #d5aa45;outline-offset:2px}.steps{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:7px;margin:15px 0 25px}.steps a{color:#21476d;text-decoration:none;border:1px solid #cad7e4;padding:12px 9px;background:#f1f5f8;font-weight:bold}.steps b{display:block;font-size:24px;color:#21476d}.steps a:hover{background:#e2ebf4}.info{background:#edf4fa}footer{border-top:1px solid #d4dce4;background:#f3f5f7;color:#364d64;font-size:13px}table{overflow-wrap:anywhere}table th{background:#e4e9ef;color:#213e68}@media(max-width:750px){main{grid-template-columns:1fr;gap:16px}header{padding:15px}.steps{grid-template-columns:repeat(2,minmax(0,1fr))}}
</style><body><div class="warn">SIMULACIÓN EDUCATIVA · SIN VALIDEZ LEGAL · SOLO IDENTIDADES FICTICIAS</div><header><div class="brandmark" aria-hidden="true">C360</div><div><h1>{{ brand }}</h1><p>Sede electrónica de certificación · Laboratorio de Formación Profesional</p></div></header><nav><a href="/">Inicio</a><a href="/empresas">Empresa360</a><a href="/solicitud">Certifica360</a><a href="/acreditacion">Acredita360</a><a href="/certificados">Certificados</a></nav><main><aside><b>Gestiones</b><a href="/empresas">Censo educativo</a><a href="/solicitud">Solicitar certificado</a><a href="/acreditacion">Acreditar identidad</a><a href="/certificados">Descarga y revocación</a><a href="/ca.pem">Certificado público de CA</a><a href="/crl.pem">Lista de revocación</a><a href="/eventos">Historial de operaciones</a></aside><article><small>Inicio / {{ title }}</small><h2>{{ title }}</h2>{% for msg in get_flashed_messages() %}<div class="info">{{msg}}</div>{% endfor %}"""+"""
{% if page=='home' %}<div class="info">Piloto local: una sola estación y roles simulados. No admite datos reales. No instale la CA en el almacén de confianza del sistema operativo.</div><h3>Obtención de un certificado de representante</h3><div class="steps"><a href="#configuracion"><b>01</b>Configuración previa</a><a href="/solicitud"><b>02</b>Solicitud vía internet</a><a href="/acreditacion"><b>03</b>Acreditar identidad</a><a href="/certificados"><b>04</b>Descarga del certificado</a></div><div class="info" id="configuracion"><strong>Configuración previa:</strong> vuelva al lanzador de Administración360 EDU y abra «Configurador de certificados». Pulse «Solicitar certificado automáticamente»; elija empresa, tipo y carpeta de destino. No instale la CA en Windows.</div><ol><li>Abrir el Configurador Certifica360 EDU y pulsar Solicitar certificado automáticamente.</li><li>Seleccionar empresa ficticia, tipo y carpeta; el configurador remitirá la CSR y mostrará el expediente.</li><li>Acreditar la solicitud en Acredita360.</li><li>Descargar el certificado público y crear P12 localmente.</li></ol><a class="button" href="/solicitud">Iniciar solicitud</a>
{% elif page=='empresas' %}<form method="post"><input type="hidden" name="csrf" value="{{session.csrf}}"><label>Nombre ficticio (incluya EDU)<input name="nombre" required maxlength="70"></label><label>Territorio<select name="territorio"><option>Canarias</option><option>Península</option></select></label><button>Crear empresa educativa</button></form><table><tr><th>Identificador</th><th>Denominación</th><th>Territorio</th></tr>{% for e in empresas %}<tr><td>{{e.id}}</td><td>{{e.nombre}}</td><td>{{e.territorio}}</td></tr>{% endfor %}</table>
{% elif page=='solicitud' %}<div class="info"><strong>¿Todavía no tiene un archivo de solicitud?</strong><p>En el lanzador Administración360 EDU, pulse <b>Configurador de certificados</b> y después <b>Solicitar certificado automáticamente</b>. El configurador genera la clave privada cifrada y remite la solicitud pública por usted. No necesita buscar ni adjuntar ningún archivo.</p>La carga manual de una CSR ya generada es una alternativa avanzada. Nunca adjunte una clave privada.</div><details {% if anterior %}open{% endif %}><summary>Solicitud manual o renovación con archivo CSR</summary><form method="post" enctype="multipart/form-data"><input type="hidden" name="csrf" value="{{session.csrf}}"><label>Empresa ficticia<select name="empresa">{% for e in empresas %}<option value="{{e.id}}" {{'selected' if anterior and anterior.empresa==e.id else ''}}>{{e.nombre}} ({{e.id}})</option>{% endfor %}</select></label><label>Tipo de certificado<select name="tipo">{% for k,v in tipos.items() %}<option value="{{k}}" {{'selected' if anterior and anterior.tipo==k else ''}}>{{v}}</option>{% endfor %}</select></label>{% if anterior %}<div class="info">Renovación educativa de {{anterior.id}}. Genere una nueva clave y CSR; el certificado anterior no se revoca automáticamente.</div><input type="hidden" name="renueva" value="{{anterior.id}}">{% endif %}<label>Solicitud CSR (.pem)<input name="csr" type="file" accept=".pem,.csr" required></label><button>Generar código de solicitud</button></form></details>
{% elif page=='acreditacion' %}<div class="info">Oficina de acreditación simulada. En este piloto cualquier operador local puede actuar como acreditador.</div><table><tr><th>Expediente</th><th>Empresa</th><th>Estado</th><th>Trámite</th></tr>{% for s in solicitudes %}<tr><td>{{s.id}}</td><td>{{s.empresa}}</td><td>{{s.estado}}</td><td>{% if s.estado=='Solicitado' %}<form method="post" action="/acreditar/{{s.id}}"><input type="hidden" name="csrf" value="{{session.csrf}}"><label><input style="width:auto;display:inline" type="checkbox" name="confirmar" required> Identidad y representación ficticias comprobadas</label><button>Acreditar</button></form>{% endif %}</td></tr>{% endfor %}</table>
{% elif page=='certificados' %}<table><tr><th>Expediente</th><th>Estado</th><th>Acciones</th></tr>{% for s in solicitudes %}<tr><td>{{s.id}}{% if s.renueva %}<br><small>Renueva {{s.renueva}}</small>{% endif %}</td><td>{{s.estado}}</td><td>{% if s.estado=='Acreditado' %}<form method="post" action="/emitir/{{s.id}}"><input type="hidden" name="csrf" value="{{session.csrf}}"><button>Emitir X.509</button></form>{% endif %}{% if s.cert %}<a href="/certificado/{{s.id}}">Descargar PEM</a> · <a href="/estado/{{s.id}}">Verificar estado</a>{% endif %}{% if s.estado=='Emitido' %}<p><a href="/solicitud?renueva={{s.id}}">Solicitar renovación</a></p><form method="post" action="/revocar/{{s.id}}"><input type="hidden" name="csrf" value="{{session.csrf}}"><button>Revocar</button></form>{% endif %}</td></tr>{% endfor %}</table>
{% elif page=='estado' %}<div class="info">Estado: {{estado}}</div><p>Titular: {{subject}}</p><p>Emisor: {{issuer}}</p><p>Serie: <code>{{serial}}</code></p><p>Válido hasta: {{expires}}</p><p>Huella SHA-256: <code>{{fingerprint}}</code></p>
{% elif page=='eventos' %}<table><tr><th>Fecha</th><th>Acción</th><th>Objeto</th></tr>{% for e in eventos %}<tr><td>{{e.fecha}}</td><td>{{e.accion}}</td><td>{{e.objeto}}</td></tr>{% endfor %}</table>{% endif %}
</article></main><footer>Certifica360 EDU · Autoridad privada de laboratorio · No afiliada a FNMT ni AEAT</footer></body></html>"""
def view(page,title,brand="Certifica360 EDU",**kw):
    return render_template_string(PAGE,page=page,title=title,brand=brand,**kw)
def listrows(table):
    assert table in ("empresas","solicitudes","eventos")
    with closing(db()) as c: return c.execute("SELECT * FROM "+table+" ORDER BY rowid DESC").fetchall()
@app.get("/")
def home(): return view("home","Servicios de certificación")
@app.route("/empresas",methods=["GET","POST"])
def empresas():
    if request.method=="POST":
        nombre=request.form.get("nombre","").strip()
        territorio=request.form.get("territorio","")
        if not re.fullmatch(r"[\w .,ÁÉÍÓÚáéíóúÑñ&-]{3,70}",nombre) or "EDU" not in nombre.upper() or territorio not in ("Canarias","Península"): abort(400)
        eid="EMP-EDU-"+secrets.token_hex(4).upper()
        with tx() as c:
            c.execute("INSERT INTO empresas VALUES (?,?,?)",(eid,nombre,territorio));audit(c,"EMPRESA",eid)
        return redirect(url_for("empresas"))
    return view("empresas","Censo de empresas ficticias","Empresa360 EDU",empresas=listrows("empresas"))
@app.route("/solicitud",methods=["GET","POST"])
def solicitud():
    if request.method=="POST":
        empresa,tipo=request.form.get("empresa"),request.form.get("tipo")
        if tipo not in TYPES or "csr" not in request.files: abort(400)
        raw=request.files["csr"].read()
        renueva=request.form.get("renueva","")
        if b"PRIVATE KEY" in raw:abort(400,"Nunca adjunte una clave privada.")
        try:
            csr=x509.load_pem_x509_csr(raw); key=csr.public_key()
            if not csr.is_signature_valid or not ((isinstance(key,rsa.RSAPublicKey) and 2048<=key.key_size<=4096) or (isinstance(key,ec.EllipticCurvePublicKey) and isinstance(key.curve,ec.SECP256R1))): abort(400)
            if csr.subject.rfc4514_string()!="CN=SOLICITUD EDU": abort(400,"Genere una CSR exclusiva de laboratorio (CN=SOLICITUD EDU).")
            if len(csr.extensions): abort(400,"La CSR educativa no debe incluir extensiones.")
            raw=csr.public_bytes(serialization.Encoding.PEM)
        except (ValueError,TypeError): abort(400,"CSR no válida")
        sid="SOL-EDU-"+secrets.token_hex(6).upper()
        with tx() as c:
            if not c.execute("SELECT id FROM empresas WHERE id=?",(empresa,)).fetchone(): abort(400)
            if renueva:
                anterior=getrow(c,renueva)
                if anterior["estado"]!="Emitido" or anterior["empresa"]!=empresa or anterior["tipo"]!=tipo:abort(409,"Renovación incompatible")
                previous=x509.load_pem_x509_csr(anterior["csr"])
                if previous.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)==key.public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo):abort(400,"Genere una nueva clave para renovar.")
            c.execute("INSERT INTO solicitudes(id,empresa,tipo,csr,estado,creado,renueva) VALUES (?,?,?,?,?,?,?)",(sid,empresa,tipo,raw,"Solicitado",now().isoformat(),renueva or None));audit(c,"RENOVACION_SOLICITADA" if renueva else "SOLICITUD",sid)
        if request.args.get("configurador")=="1":return jsonify(expediente=sid),201
        flash("Código de solicitud: "+sid)
        return redirect(url_for("acreditacion"))
    anterior=None
    if request.args.get("renueva"):
        with closing(db()) as c:anterior=getrow(c,request.args["renueva"])
        if anterior["estado"]!="Emitido":abort(409)
    return view("solicitud","Solicitar renovación" if anterior else "Solicitar certificado",empresas=listrows("empresas"),tipos=TYPES,anterior=anterior)
@app.get("/configurador/solicitud")
def configurador_solicitud():
    return jsonify(csrf=session["csrf"],empresas=[{"id":e["id"],"nombre":e["nombre"]} for e in listrows("empresas")],tipos=TYPES)
@app.get("/acreditacion")
def acreditacion(): return view("acreditacion","Expedientes de acreditación","Acredita360 EDU",solicitudes=listrows("solicitudes"))
@app.post("/acreditar/<sid>")
def acreditar(sid):
    if request.form.get("confirmar")!="on": abort(400)
    with tx() as c:
        c.execute("BEGIN IMMEDIATE");row=getrow(c,sid)
        if row["estado"]!="Solicitado": abort(409)
        c.execute("UPDATE solicitudes SET estado='Acreditado' WHERE id=?",(sid,));audit(c,"ACREDITACION",sid)
    return redirect(url_for("certificados"))
@app.get("/certificados")
def certificados(): return view("certificados","Emisión y gestión de certificados",solicitudes=listrows("solicitudes"))
@app.post("/emitir/<sid>")
def emitir(sid):
    with tx() as c:
        c.execute("BEGIN IMMEDIATE");row=getrow(c,sid)
        if row["estado"]!="Acreditado": abort(409)
        issue(c,row)
    return redirect(url_for("certificados"))
@app.post("/revocar/<sid>")
def revocar(sid):
    with tx() as c:
        c.execute("BEGIN IMMEDIATE");row=getrow(c,sid)
        if row["estado"]!="Emitido": abort(409)
        c.execute("UPDATE solicitudes SET estado='Revocado',revocado=? WHERE id=?",(now().isoformat(),sid));audit(c,"REVOCACION",sid)
    return redirect(url_for("certificados"))
@app.get("/certificado/<sid>")
def descarga(sid):
    with closing(db()) as c: row=getrow(c,sid)
    if not row["cert"]: abort(404)
    return Response(row["cert"],mimetype="application/x-pem-file",headers={"Content-Disposition":"attachment; filename="+sid+".pem"})
@app.get("/estado/<sid>")
def estado(sid):
    with closing(db()) as c: row=getrow(c,sid)
    if not row["cert"]: abort(404)
    cert=x509.load_pem_x509_certificate(row["cert"]); _,issuer=ca()
    try: cert.verify_directly_issued_by(issuer)
    except Exception: abort(500,"Certificado no verificable")
    status="Revocado" if row["revocado"] else "Vigente" if cert.not_valid_before_utc<=now()<=cert.not_valid_after_utc else "Fuera de vigencia"
    return view("estado","Inspector X.509",estado=status,subject=cert.subject.rfc4514_string(),issuer=cert.issuer.rfc4514_string(),serial=str(cert.serial_number),expires=cert.not_valid_after_utc.isoformat(),fingerprint=cert.fingerprint(hashes.SHA256()).hex().upper())
@app.get("/ca.pem")
def public_ca():
    return Response((DATA/"ca-cert.pem").read_bytes(),mimetype="application/x-pem-file",headers={"Content-Disposition":"attachment; filename=certifica360-edu-ca.pem"})
@app.get("/crl.pem")
def crl():
    key,issuer=ca(); t=now()
    builder=x509.CertificateRevocationListBuilder().issuer_name(issuer.subject).last_update(t).next_update(t+timedelta(days=1))
    with closing(db()) as c: rows=c.execute("SELECT serial,revocado FROM solicitudes WHERE revocado IS NOT NULL").fetchall()
    for r in rows:
        builder=builder.add_revoked_certificate(x509.RevokedCertificateBuilder().serial_number(int(r["serial"])).revocation_date(datetime.fromisoformat(r["revocado"])).build())
    result=builder.sign(key,hashes.SHA256())
    return Response(result.public_bytes(serialization.Encoding.PEM),mimetype="application/pkix-crl",headers={"Content-Disposition":"attachment; filename=certifica360-edu-crl.pem"})
@app.get("/eventos")
def eventos(): return view("eventos","Historial de operaciones",eventos=listrows("eventos"))
if __name__=="__main__":
    os.umask(0o077); init(); ca()
    app.run(host="127.0.0.1",port=8765,debug=False,use_reloader=False)
