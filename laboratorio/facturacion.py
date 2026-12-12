"""Facturación educativa local. No exponer a redes ni usar certificados reales."""
import os, secrets, hmac, sqlite3, threading, re, time
from pathlib import Path
from contextlib import closing, contextmanager
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone
from flask import Flask, request, session, abort, redirect, flash, render_template_string, Response
from cryptography.hazmat.primitives.serialization import pkcs12, Encoding
import aeat360 as aeat
import envio
import documentos
import gestion, calculos, sys
import incidencias
import noverifactu
import inspeccion360

DATA=Path(os.environ.get("EDU_DATA","./datos-edu")).resolve()
MODES={"libre":("Facturación gratuita EDU","LIBRE-EDU-1","G"),"erp":("VeriFactu360 EDU","ERP-EDU-1","V")}
CATALOG={"S01":"Servicios administrativos","S02":"Material de oficina","S03":"Gestión documental"}
CLIENTS={"CLI-EDU-01":"Comercial Insular EDU","CLI-EDU-02":"Distribuciones Atlántico EDU"}
RATES={"IGIC":("0","3","7","9.5","15","20"),"IVA":("0","4","10","21")}
app=Flask(__name__)
app.config.update(SESSION_COOKIE_NAME="facturacion360_session",SECRET_KEY=secrets.token_hex(32),MAX_CONTENT_LENGTH=9*1024*1024,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE="Strict",TRUSTED_HOSTS=["127.0.0.1","localhost"])
LOCK=threading.RLock()
credential=None
offline=False
def now():return datetime.now(timezone.utc).isoformat()
def db():
    c=sqlite3.connect(DATA/"facturacion.sqlite",timeout=10);c.row_factory=sqlite3.Row;return c
@contextmanager
def tx():
    with closing(db()) as c,c:yield c
def init():
    incidencias.init(DATA)
    noverifactu.init(DATA)
    if not (DATA/"laboratorio.sqlite").exists():raise RuntimeError("Inicialice Certifica360 primero.")
    with tx() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS facturas(id INTEGER PRIMARY KEY,empresa TEXT NOT NULL,modo TEXT NOT NULL,numero TEXT NOT NULL,cliente TEXT NOT NULL,concepto TEXT NOT NULL,cantidad INTEGER NOT NULL,precio TEXT NOT NULL,xml BLOB NOT NULL,huella TEXT NOT NULL,estado TEXT NOT NULL,respuesta BLOB,detalle TEXT NOT NULL DEFAULT '',intentos INTEGER NOT NULL DEFAULT 0,creado TEXT NOT NULL,UNIQUE(empresa,numero));
        CREATE TABLE IF NOT EXISTS eventos(id INTEGER PRIMARY KEY,fecha TEXT NOT NULL,accion TEXT NOT NULL,factura INTEGER,detalle TEXT NOT NULL);
        """)
        gestion.schema(c)
        c.execute("CREATE TABLE IF NOT EXISTS intentos_edu(id INTEGER PRIMARY KEY,factura INTEGER NOT NULL,fecha TEXT NOT NULL,http INTEGER,estado TEXT NOT NULL,detalle TEXT NOT NULL,respuesta BLOB)")
def event(c,action,fid,detail):c.execute("INSERT INTO eventos(fecha,accion,factura,detalle) VALUES (?,?,?,?)",(now(),action,fid,detail))
def empresa_info(e):
    with closing(sqlite3.connect(DATA/"laboratorio.sqlite")) as c:r=c.execute("SELECT nombre,territorio FROM empresas WHERE id=?",(e,)).fetchone()
    if not r:raise ValueError("Empresa ficticia no encontrada")
    return r
def install_cert(raw,password):
    global credential
    key,cert,_=pkcs12.load_key_and_certificates(raw,password)
    if not key or not cert:raise ValueError("P12 incompleto")
    empresa=aeat.authenticate(cert.public_bytes(Encoding.DER))
    empresa_info(empresa)
    with LOCK:credential=(raw,password,empresa,cert.serial_number)
    return empresa
def emit(m,client,product,qty,price,rate,kind,sim_error=False):
    if m not in MODES or product not in CATALOG or kind not in ("F1","F2") or (m=="libre" and kind!="F1"):raise ValueError("Tipo de factura o artículo no válido")
    if kind=="F1" and client not in CLIENTS:raise ValueError("Seleccione cliente")
    if kind=="F2":client="Consumidor final EDU"
    if not re.fullmatch(r"[1-9][0-9]{0,3}",str(qty)) or not re.fullmatch(r"[0-9]{1,6}(\.[0-9]{1,2})?",price):raise ValueError("Cantidad o precio no válidos")
    with LOCK:
        if not credential:raise ValueError("Importe el certificado educativo")
        raw,pw,empresa,_=credential
        _,cert,_=pkcs12.load_key_and_certificates(raw,pw)
        aeat.authenticate(cert.public_bytes(Encoding.DER))
        _,territory=empresa_info(empresa)
        tax="IGIC" if territory=="Canarias" else "IVA"
        if rate not in RATES[tax]:raise ValueError("Tipo impositivo no permitido en este supuesto")
        _,system,prefix=MODES[m]
        with tx() as c:
            c.execute("BEGIN IMMEDIATE")
            last=c.execute("SELECT huella,numero FROM facturas WHERE empresa=? AND modo=? ORDER BY id DESC LIMIT 1",(empresa,m)).fetchone()
            ordinary=c.execute("SELECT numero FROM facturas WHERE empresa=? AND modo=? AND numero LIKE ? ORDER BY id DESC LIMIT 1",(empresa,m,prefix+"-EDU-%")).fetchone()
            number=int(ordinary["numero"].split("-")[-1])+1 if ordinary else 1
            numero=f"{prefix}-EDU-{number:06d}"
            base=str(Decimal(price)*int(qty))
            xml=envio.prepare(empresa,numero,system,base,rate,tax,last["huella"] if last else "")
            d=aeat.parse(xml);d["TipoFactura"]=kind;d["DescripcionOperacion"]="ERROR DE TRANSCRIPCION EDU" if sim_error else CATALOG[product];d["HuellaRegistro"]=aeat.hash_record(d)
            aeat.validate(d);xml=aeat.envelope("RegistroAlta",d)
            cur=c.execute("INSERT INTO facturas(empresa,modo,numero,cliente,concepto,cantidad,precio,xml,huella,estado,creado) VALUES (?,?,?,?,?,?,?,?,?,'Pendiente',?)",(empresa,m,numero,CLIENTS.get(client,client),CATALOG[product],int(qty),price,xml,d["HuellaRegistro"],now()))
            fid=cur.lastrowid;event(c,"EXPEDICION",fid,numero)
        return fid
def rectify(m,fid,kind,method,newbase):
    if m not in MODES or kind not in aeat.RECT or method not in ("I","S") or not re.fullmatch(r"[0-9]{1,10}(\.[0-9]{1,2})?",newbase):raise ValueError("Datos de rectificación")
    with LOCK:
        if not credential:raise ValueError("Importe certificado")
        raw,pw,empresa,_=credential
        _,cert,_=pkcs12.load_key_and_certificates(raw,pw)
        aeat.authenticate(cert.public_bytes(Encoding.DER))
        _,system,prefix=MODES[m]
        with tx() as c:
            c.execute("BEGIN IMMEDIATE")
            o=c.execute("SELECT * FROM facturas WHERE id=? AND empresa=? AND modo=? AND estado='Aceptada'",(fid,empresa,m)).fetchone()
            if not o:raise ValueError("Original no aceptado")
            orig=aeat.parse(o["xml"])
            if "LineasEDU" in orig or orig["TipoFactura"] not in ("F1","F2") or (orig["TipoFactura"]=="F2")!=(kind=="R5"):raise ValueError("Tipo incompatible")
            for r in c.execute("SELECT xml FROM facturas WHERE empresa=? AND modo=?",(empresa,m)):
                p=aeat.parse(r["xml"])
                if p.get("FacturaRectificada")==o["numero"] or (p.get("TipoOperacion")=="Anulacion" and p["NumSerieFactura"]==o["numero"]):raise ValueError("Original ya rectificado o anulado en este supuesto")
            last=c.execute("SELECT huella FROM facturas WHERE empresa=? AND modo=? ORDER BY id DESC LIMIT 1",(empresa,m)).fetchone()
            seq=c.execute("SELECT numero FROM facturas WHERE empresa=? AND modo=? AND numero LIKE ? ORDER BY id DESC LIMIT 1",(empresa,m,prefix+"-R-EDU-%")).fetchone()
            numero=f"{prefix}-R-EDU-{(int(seq['numero'].split('-')[-1])+1 if seq else 1):06d}"
            b=Decimal(newbase).quantize(Decimal(".01"));q=(b*Decimal(orig["TipoImpositivo"])/100).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
            if method=="I":b-=Decimal(orig["Base"]);q-=Decimal(orig["CuotaTotal"])
            d=dict(orig);d.update(NumSerieFactura=numero,FechaExpedicionFactura=datetime.now().date().isoformat(),FechaHoraHusoGenRegistro=datetime.now().astimezone().isoformat(timespec="seconds"),TipoFactura=kind,Huella=last["huella"],Base=str(b),CuotaTotal=str(q),ImporteTotal=str(b+q),FacturaRectificada=o["numero"],FechaRectificada=orig["FechaExpedicionFactura"],TipoRectificativa=method,BaseRectificada=orig["Base"],CuotaRectificada=orig["CuotaTotal"])
            d["HuellaRegistro"]=aeat.hash_record(d);aeat.validate(d)
            xml=aeat.envelope("RegistroAlta",d)
            cur=c.execute("INSERT INTO facturas(empresa,modo,numero,cliente,concepto,cantidad,precio,xml,huella,estado,creado) VALUES (?,?,?,?,?,?,?,?,?,'Pendiente',?)",(empresa,m,numero,o["cliente"],"Rectificación de "+o["numero"],1,str(b),xml,d["HuellaRegistro"],now()))
            event(c,"RECTIFICACION",cur.lastrowid,numero);return cur.lastrowid
def operation(m,fid,kind):
    if m not in MODES or kind not in ("Anulacion","Subsanacion"):raise ValueError("Operación")
    with LOCK:
        if not credential:raise ValueError("Importe certificado")
        raw,pw,empresa,_=credential
        _,cert,_=pkcs12.load_key_and_certificates(raw,pw)
        aeat.authenticate(cert.public_bytes(Encoding.DER))
        with tx() as c:
            c.execute("BEGIN IMMEDIATE")
            o=c.execute("SELECT * FROM facturas WHERE id=? AND empresa=? AND modo=? AND estado='Aceptada'",(fid,empresa,m)).fetchone()
            if not o:raise ValueError("Original no aceptado")
            orig=aeat.parse(o["xml"])
            if orig.get("TipoFactura") not in ("F1","F2"):raise ValueError("Solo altas ordinarias")
            for r in c.execute("SELECT xml FROM facturas WHERE empresa=? AND modo=?",(empresa,m)):
                p=aeat.parse(r["xml"])
                if p.get("FacturaRectificada")==o["numero"] or (p.get("TipoOperacion") and p["NumSerieFactura"]==o["numero"] and (p["TipoOperacion"]=="Anulacion" or p["TipoOperacion"]==kind)):raise ValueError("Operación previa incompatible")
            last=c.execute("SELECT huella FROM facturas WHERE empresa=? AND modo=? ORDER BY id DESC LIMIT 1",(empresa,m)).fetchone()
            ident="OP-EDU-"+secrets.token_hex(12).upper()
            d={k:orig[k] for k in ("IDEmisorFactura","NumSerieFactura","FechaExpedicionFactura","Sistema")}
            d.update(IDOperacion=ident,TipoOperacion=kind,Motivo="OPERACION_INEXISTENTE" if kind=="Anulacion" else "ERROR_TRANSCRIPCION_EDU",Huella=last["huella"],FechaHoraHusoGenRegistro=datetime.now().astimezone().isoformat(timespec="seconds"))
            if kind=="Subsanacion":
                if orig.get("DescripcionOperacion")!="ERROR DE TRANSCRIPCION EDU":raise ValueError("Solo el error de transcripción preparado para esta práctica")
                d.update(DescripcionOperacion=o["concepto"],AltaOriginal=orig["HuellaRegistro"])
            d["HuellaRegistro"]=aeat.hash_record(d);aeat.validate(d)
            xml=aeat.envelope("Registro"+kind,d)
            cur=c.execute("INSERT INTO facturas(empresa,modo,numero,cliente,concepto,cantidad,precio,xml,huella,estado,creado) VALUES (?,?,?,?,?,?,?,?,?,'Pendiente',?)",(empresa,m,ident,o["cliente"],kind+" de "+o["numero"],0,"0.00",xml,d["HuellaRegistro"],now()))
            event(c,kind.upper(),cur.lastrowid,ident);return cur.lastrowid
def process():
    # One operator; serial dispatch per chain. A rejected predecessor blocks later records.
    with LOCK:
        if offline or not credential:return
        raw,pw,empresa,_=credential
        with closing(db()) as c:
            rows=c.execute("SELECT * FROM facturas WHERE empresa=? AND estado='Pendiente' ORDER BY id",(empresa,)).fetchall()
        for row in rows:
            with closing(db()) as c:
                block=c.execute("SELECT 1 FROM facturas WHERE empresa=? AND modo=? AND id<? AND estado!='Aceptada' LIMIT 1",(empresa,row["modo"],row["id"])).fetchone()
            if block:continue
            state="Pendiente";response=None;detail="";status=None
            try:
                status,response=envio.send(row["xml"],raw,pw,DATA/"aeat-server.pem")
                d=aeat.parse(response,"Respuesta");detail=d.get("CodigoEDU","")+" "+d.get("Descripcion","")
                if status==200:state="Aceptada" if d.get("EstadoRegistro") in ("Correcto","AceptadoConErrores") else "Rechazada"
            except Exception:
                detail="Sin respuesta verificable; registro conservado para reintento."
            with tx() as c:
                c.execute("UPDATE facturas SET estado=?,respuesta=?,detalle=?,intentos=intentos+1 WHERE id=?",(state,response,detail,row["id"]))
                c.execute("INSERT INTO intentos_edu(factura,fecha,http,estado,detalle,respuesta) VALUES (?,?,?,?,?,?)",(row["id"],now(),status,state,detail,response))
                event(c,"REMISION",row["id"],detail)
def worker(stop):
    while not stop.wait(10):
        try:process()
        except Exception:app.logger.exception("Error de cola local")
def audit(empresa,m):
    with closing(db()) as c:rows=c.execute("SELECT * FROM facturas WHERE empresa=? AND modo=? ORDER BY id",(empresa,m)).fetchall()
    prev="";result=[]
    for row in rows:
        try:
            d=aeat.parse(row["xml"]);aeat.validate(d)
            ok=d["Huella"]==prev and d["HuellaRegistro"]==row["huella"]
        except Exception:ok=False
        result.append((row["numero"],ok));prev=row["huella"]
    return result
@app.before_request
def csrf():
    if "csrf" not in session:session["csrf"]=secrets.token_urlsafe(32)
    if request.method=="POST" and not hmac.compare_digest(session["csrf"],request.form.get("csrf","")):abort(403,"La sesión del formulario ha caducado. Vuelva a abrir el formulario desde el menú y repita la operación; no se ha guardado.")
@app.after_request
def security(r):
    r.headers["Cache-Control"]="no-store";r.headers["X-Content-Type-Options"]="nosniff"
    r.headers["Content-Security-Policy"]="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    return r
PAGE="""<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{{title}}</title><style>
*{box-sizing:border-box}body{margin:0;font:15px/1.5 Arial,sans-serif;background:#f4f6f8;color:#24374a}header{background:{{color}};color:white;padding:18px 4%}header h1{margin:0;font-size:25px}nav{background:white;padding:12px 4%;border-bottom:1px solid #ccd7e0}a{color:{{color}}}nav a{margin-right:18px}.warn{background:#fce8b5;padding:8px;text-align:center;font-weight:bold}main{max-width:1250px;margin:auto;padding:20px;display:grid;grid-template-columns:215px 1fr;gap:20px}aside,article{background:white;border:1px solid #ccd7e0;padding:18px;min-width:0}aside{align-self:start}aside a{display:block;padding:9px 0;border-bottom:1px solid #ddd}h2,h3{color:{{color}}}h2{margin-top:0}.info{background:#edf5fa;padding:12px;border-left:4px solid {{color}};margin:12px 0}.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}label{display:block;font-weight:bold;margin:8px 0}input,select{width:100%;display:block;padding:9px;border:1px solid #9aafbf;font:inherit}button{background:{{color}};color:white;padding:10px 15px;border:0;border-radius:4px;cursor:pointer;font:inherit;margin:8px 0}.stats{display:flex;gap:14px;flex-wrap:wrap}.stat{padding:15px;background:#eef3f6;flex:1}.stat strong{font-size:23px;display:block}table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:left;padding:9px;border-bottom:1px solid #dce5ec;overflow-wrap:anywhere}th{background:#e8f0f6}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef3f6;padding:12px;font-size:12px}footer{padding:18px;text-align:center}@media(max-width:780px){main,.grid{grid-template-columns:1fr}table{font-size:12px}}@media print{nav,aside,button,.no-print,footer{display:none}main{display:block}article{border:0}}
/* Diseño diferenciado: sede tributaria de formación frente a ERP. */
body{background:#fff;font-size:15px}header{background:#fff;color:#183b63;border-bottom:3px solid #176098;padding:18px max(4%,20px);display:flex;align-items:center;gap:16px}header h1{font-size:26px;letter-spacing:-.4px}header .mark{font-size:21px;font-weight:bold;background:#174e83;color:white;padding:13px;border-bottom:4px solid #d5aa45}body.erp header{background:#102e47;color:white;border-color:#087b8c}body.erp header .mark{background:#087b8c}.warn{background:#ffedb9;font-size:13px;color:#332800}nav{background:#edf1f4;display:flex;flex-wrap:wrap;gap:6px;padding:8px max(4%,20px)}nav a{margin:0;padding:7px 10px;text-decoration:none;color:#175180}nav a:hover,nav a:focus-visible{background:#dce7f1}main{max-width:1380px;grid-template-columns:220px minmax(0,1fr);gap:20px;padding:22px}aside{background:#f3f6f8;border:1px solid #cddbe5;border-top:4px solid #176098;padding:13px}aside a{text-decoration:none}article{border:0;padding:5px 8px}article>small{display:block;color:#546879;border-bottom:1px solid #d5dfe7;margin-bottom:12px;padding-bottom:8px}h2{font-size:26px;color:#193e65}h3{font-size:19px;color:#193e65}.section-title{background:#eaf3f9;border:1px solid #d5e2eb;color:#24374a;font-weight:600;padding:9px 12px;margin:12px 0}.tax-panel{border:1px solid #cbd6de;min-width:0;padding:0 12px 10px}.tax-panel h3{margin:0 -12px 12px;padding:8px 12px;background:#edf2f5;border-bottom:1px solid #cbd6de;font-weight:500}.tax-panel a{display:block;padding:7px 0;color:#12588d;text-decoration:underline}.tax-home{display:grid;grid-template-columns:2fr 1fr;gap:18px;margin:20px 0}.workflow{background:#eef3f8;border-left:4px solid #176098;padding:10px 12px;margin:12px 0}.info{background:#edf5fa}button{background:#145c94;border:1px solid #145c94;border-radius:3px}body.erp button{background:#087b8c;border-color:#087b8c}body.erp aside{border-top-color:#087b8c}input,select{border:1px solid #b2c1cd;border-radius:2px;background:#fff}button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #d5aa45;outline-offset:2px}th{background:#176098;color:white}body.erp th{background:#23534f}tbody tr:nth-child(even){background:#f5f8fa}.stats .stat{border:1px solid #d3e2e7;border-left:4px solid #087b8c;background:#f1f8f8}footer{background:#f1f4f6;border-top:1px solid #cbd6de;color:#40556a;font-size:13px}pre{max-width:100%;overflow:auto}body.libre main{grid-template-columns:minmax(0,1fr)}body.libre aside{display:none}body.libre article{padding:0 6px}body.libre article>small{background:#edf1f4;padding:9px 12px}body.libre form{max-width:1040px}body.libre .grid{grid-template-columns:repeat(2,minmax(0,1fr))}@media(max-width:780px){main,.tax-home,body.libre .grid{grid-template-columns:1fr}header{padding:12px}header h1{font-size:20px}article{padding:0}table{table-layout:fixed}} 
</style><body class="{{m}}"><header><div class="mark" aria-hidden="true">{{"V360" if m=="erp" else "T360"}}</div><div><h1>{{title}}</h1><div>{{subtitle}}</div></div></header><div class="warn">SIMULACIÓN EDUCATIVA · SIN VALIDEZ FISCAL · NO INTRODUZCA DATOS REALES</div><nav><a href="/libre">Facturación gratuita EDU</a><a href="/erp">VeriFactu360 empresarial</a><a href="/erp/certificado">Certificado</a><a href="/no-vf">NO VERI*FACTU EDU</a><a href="/inspeccion">Inspeccion360</a></nav><main><aside><b>Gestiones</b>{% for label,route in links %}<a href="/{{m}}/{{route}}">{{label}}</a>{% endfor %}<div class="info">{{empresa or 'Sin certificado'}}<br>{{'Conexión interrumpida' if offline else 'Conexión habilitada'}}</div></aside><article><small>Inicio / {{heading}}</small><h2>{{heading}}</h2>{% for msg in get_flashed_messages() %}<div class="info">{{msg}}</div>{% endfor %}
{% if page=='certificado' %}<p>Importe solo el PKCS#12 emitido por Certifica360 EDU. Se conserva en memoria durante esta ejecución, no en la base de datos.</p><form method="post" enctype="multipart/form-data"><input type="hidden" name="csrf" value="{{session.csrf}}"><label>Archivo P12/PFX<input type="file" name="p12" accept=".p12,.pfx" required></label><label>Contraseña educativa<input type="password" name="password" required autocomplete="off"></label><button>Importar y verificar</button></form><form method="post" action="/{{m}}/olvidar"><input type="hidden" name="csrf" value="{{session.csrf}}"><button>Retirar certificado de memoria</button></form>
{% elif not empresa %}<div class="info">Importe primero un certificado educativo.</div><a href="/{{m}}/certificado">Configurar certificado</a>
{% elif page=='inicio' %}{% if m=='libre' %}<p>Servicio de facturación de la sede tributaria educativa. Emita y consulte facturas de práctica; los registros se remiten únicamente a AEAT360 EDU.</p><div class="tax-home"><section class="tax-panel"><h3>Gestión de facturas</h3><a href="/libre/nueva">Emisión de facturas</a><a href="/libre/facturas">Consulta de facturas</a><a href="/libre/borradores">Borradores</a></section><section class="tax-panel"><h3>Otros servicios</h3><a href="/libre/certificado">Identificación / certificado</a><a href="/libre/gestion/clientes">Clientes</a><a href="/libre/gestion/articulos">Productos y servicios</a><a href="/libre/envios">Comunicaciones educativas</a></section></div>{% endif %}<div class="stats">{% for k,v in counts.items() %}<div class="stat">{{k}}<strong>{{v}}</strong></div>{% endfor %}</div>{% if m=='erp' %}<h3>Gestiones disponibles</h3>{% for label,route in links %}<p><a href="/{{m}}/{{route}}">{{label}}</a></p>{% endfor %}{% endif %}
{% elif page=='nueva' %}{% if m=='libre' %}<div class="workflow">Cumplimentar datos de la factura · Expedición educativa · Consulta del resultado</div><div class="section-title">Datos del obligado a la emisión</div>{% endif %}<p>Emisor: {{nombre}} · {{tax}} · Serie {{prefix}}-EDU</p><p><a href="/{{m}}/borrador/nuevo">Preparar factura de varias líneas y descuentos</a></p><form method="post"><input type="hidden" name="csrf" value="{{session.csrf}}">{% if m=='libre' %}<div class="section-title">Destinatario, tipología y datos de la operación</div>{% endif %}<div class="grid"><label>Tipo de factura<select name="kind"><option value="F1">Completa</option>{% if m=='erp' %}<option value="F2">Simplificada</option>{% endif %}</select></label><label>Cliente<select name="client">{% for k,v in clients.items() %}<option value="{{k}}">{{v}}</option>{% endfor %}</select></label><label>Concepto<select name="product">{% for k,v in catalog.items() %}<option value="{{k}}">{{v}}</option>{% endfor %}</select></label><label>Unidades<input name="qty" type="number" min="1" max="9999" value="1" required></label><label>Precio unitario (€)<input name="price" type="number" min="0" max="999999" step=".01" value="1000.00" required></label><label>{{tax}} (%)<select name="rate">{% for v in rates %}<option {{'selected' if v==default_rate else ''}}>{{v}}</option>{% endfor %}</select></label></div>{% if m=='libre' %}<div class="info">En la aplicación real se validan y previsualizan los datos antes de firmar y enviar. En este ejercicio simplificado, puede preparar un borrador de varias líneas para revisar los importes antes de la expedición.</div>{% endif %}<p>Al expedir se asigna número y se genera el registro encadenado. No se puede editar después.</p><label><input style="width:auto;display:inline" type="checkbox" name="sim_error" value="1"> Práctica: simular error de transcripción de la descripción en el registro (no en la factura)</label><button>Expedir factura educativa</button></form>
{% elif page=='incidencias' %}<div class="info">Control de un solo operador. La incidencia se aplica a la siguiente petición válida y autenticada de esta empresa y sistema. Puede ser consumida por la cola automática; expida primero con la conexión interrumpida si desea preparar una práctica.</div><p>Incidencia preparada: <strong>{{cases.get(active,'Ninguna')}}</strong></p><form method="post"><input type="hidden" name="csrf" value="{{session.csrf}}"><label>Seleccionar supuesto<select name="case">{% for k,v in cases.items() %}<option value="{{k}}">{{v}}</option>{% endfor %}</select></label><button name="action" value="arm">Preparar siguiente envío</button><button name="action" value="clear">Cancelar incidencia</button></form><p><a href="/{{m}}/envios">Ir a comunicaciones</a></p><h3>Historial de incidencias</h3><table><tr><th>Fecha</th><th>Acción</th><th>Supuesto</th><th>Registro</th></tr>{% for h in history %}<tr><td>{{h.fecha}}</td><td>{{h.accion}}</td><td>{{cases.get(h.caso,h.caso)}}</td><td>{{h.registro}}</td></tr>{% endfor %}</table>
{% elif page=='facturas' or page=='envios' %}{% if page=='envios' %}<form method="post" action="/{{m}}/conexion"><input type="hidden" name="csrf" value="{{session.csrf}}"><button>{{'Restablecer conexión' if offline else 'Simular desconexión'}}</button></form><form method="post" action="/{{m}}/procesar"><input type="hidden" name="csrf" value="{{session.csrf}}"><button>Procesar cola ahora</button></form><p>La cola se procesa automáticamente cada diez segundos mientras el programa está abierto. Los rechazos bloquean los registros posteriores de la misma cadena.</p>{% endif %}<table><tr><th>Factura</th><th>Cliente</th><th>Estado</th><th>Intentos</th><th>Detalle</th></tr>{% for r in rows %}<tr><td><a href="/{{m}}/detalle/{{r.id}}">{{r.numero}}</a></td><td>{{r.cliente}}</td><td>{{r.estado}}</td><td>{{r.intentos}}</td><td>{{r.detalle}}{% if r.estado=="Rechazada" and r.detalle.startswith("EDU-SIM-RECHAZO ") %}<form method="post" action="/{{m}}/reintentar/{{r.id}}"><input type="hidden" name="csrf" value="{{session.csrf}}"><button>Reintentar rechazo simulado</button></form>{% endif %}</td></tr>{% endfor %}</table>
{% elif page=='rectificar' %}<div class="info">Original: {{row.numero}} · Base {{d.Base}} EUR · Cuota {{d.CuotaTotal}} EUR. Este ejercicio mantiene el tipo impositivo y admite una rectificación por factura original aceptada.</div><form method="post"><input type="hidden" name="csrf" value="{{session.csrf}}"><label>Tipo de rectificativa<select name="kind">{% if d.TipoFactura=='F2' %}<option>R5</option>{% else %}{% for k in ['R1','R2','R3','R4'] %}<option>{{k}}</option>{% endfor %}{% endif %}</select></label><label>Modalidad<select name="method"><option value="I">Por diferencias (I)</option><option value="S">Por sustitución (S)</option></select></label><label>Nueva base correcta (€)<input name="newbase" type="number" step=".01" min="0" max="9999999999" value="{{d.Base}}" required></label><button>Expedir rectificativa educativa</button></form>
{% elif page=='operacion' %}<div class="info">Registro de {{d.TipoOperacion}} · No es una nueva factura ni tiene numeración fiscal propia.</div><p>Factura original: {{d.NumSerieFactura}} · {{d.FechaExpedicionFactura}}</p><p>Identificador técnico: {{d.IDOperacion}}</p><p>Motivo: {{d.Motivo}}</p>{% if d.DescripcionOperacion %}<p>Descripción correcta: {{d.DescripcionOperacion}}</p>{% endif %}<p>Estado: {{row.estado}}</p><p><a href="/{{m}}/intentos/{{row.id}}">Historial de envíos</a> · <a href="/{{m}}/xml/{{row.id}}">Descargar registro XML</a>{% if row.respuesta %} · <a href="/{{m}}/respuesta/{{row.id}}">Descargar respuesta</a>{% endif %}</p><h3>Huella anterior</h3><pre>{{d.Huella}}</pre><h3>Huella propia</h3><pre>{{row.huella}}</pre><h3>Registro de operación</h3><pre>{{xml}}</pre><h3>Respuesta</h3><pre>{{response}}</pre>
{% elif page=='corregir' %}<div class="info">Factura {{row.numero}}. No se modifica el documento ni el XML original. Seleccione únicamente el supuesto que proceda.</div><form method="post"><input type="hidden" name="csrf" value="{{session.csrf}}"><label>Procedimiento<select name="kind"><option value="Anulacion">Anulación: operación inexistente</option><option value="Subsanacion">Subsanación: error de transcripción simulado</option></select></label><label><input style="width:auto;display:inline" type="checkbox" name="confirmar" required> Confirmo que es el supuesto educativo indicado y que no procede una factura rectificativa.</label><button>Generar registro adicional</button></form>
{% elif page=='detalle' %}<h3>Factura {{row.numero}}</h3>{% if d.TipoRectificativa %}<div class="info">Rectificativa {{d.TipoFactura}} / {{d.TipoRectificativa}} · Original {{d.FacturaRectificada}} ({{d.FechaRectificada}}) · Base original {{d.BaseRectificada}} € · Cuota original {{d.CuotaRectificada}} €</div>{% endif %}<p>{{nombre}} · {{row.empresa}}</p><p>Destinatario: {{row.cliente}}</p><p>Fecha: {{d.FechaExpedicionFactura}}</p>{% if multi %}<table><tr><th>Concepto</th><th>Unidades</th><th>Precio</th><th>Descuento</th><th>Tipo</th><th>Base</th></tr>{% for l in multi.lineas %}<tr><td>{{l.concepto}}</td><td>{{l.cantidad}}</td><td>{{l.precio}}</td><td>{{l.descuento}} %</td><td>{{l.tipo}} %</td><td>{{l.base}} €</td></tr>{% endfor %}</table><h3>Desglose {{d.Impuesto}}</h3><table><tr><th>Tipo</th><th>Base</th><th>Cuota</th></tr>{% for g in multi.desglose %}<tr><td>{{g.tipo}} %</td><td>{{g.base}}</td><td>{{g.cuota}}</td></tr>{% endfor %}</table><p>Base: {{d.Base}} € · Cuota total: {{d.CuotaTotal}} €</p>{% else %}<table><tr><th>Concepto</th><th>Unidades</th><th>Precio</th></tr><tr><td>{{row.concepto}}</td><td>{{row.cantidad}}</td><td>{{row.precio}} €</td></tr></table><p>Base: {{d.Base}} € · {{d.Impuesto}} {{d.TipoImpositivo}} %: {{d.CuotaTotal}} €</p>{% endif %}<h3>Total: {{d.ImporteTotal}} €</h3><p>Estado: {{row.estado}}</p><div class="no-print">{% if row.estado=="Aceptada" and d.TipoFactura in ["F1","F2"] %}<p>{% if not multi %}<a href="/{{m}}/rectificar/{{row.id}}">Emitir rectificativa</a> · {% endif %}<a href="/{{m}}/corregir/{{row.id}}">Anulación o subsanación del registro</a></p>{% endif %}<a href="/{{m}}/intentos/{{row.id}}">Historial de envíos</a> · <a href="/{{m}}/pdf/{{row.id}}">Descargar factura PDF y QR</a> · <a href="{{cotejo_link}}">Cotejar en AEAT360 EDU</a> · <a href="/{{m}}/xml/{{row.id}}">Descargar registro XML</a>{% if row.respuesta %} · <a href="/{{m}}/respuesta/{{row.id}}">Descargar respuesta</a>{% endif %}<h3>Huella anterior</h3><pre>{{d.Huella or 'Primer registro'}}</pre><h3>Huella propia</h3><pre>{{row.huella}}</pre><h3>Cadena de cálculo</h3><pre>{{hash_text}}</pre><h3>Registro remitido</h3><pre>{{xml}}</pre><h3>Respuesta del receptor</h3><pre>{{response}}</pre></div>
{% elif page=='intentos' %}<p>Historial de remisiones: {{row.numero}}. Cada intento se conserva por separado; el XML expedido no cambia.</p><table><tr><th>Fecha</th><th>HTTP</th><th>Estado</th><th>Detalle</th></tr>{% for a in attempts %}<tr><td>{{a.fecha}}</td><td>{{a.http or 'Sin respuesta'}}</td><td>{{a.estado}}</td><td>{{a.detalle}}</td></tr>{% endfor %}</table><a href="/{{m}}/detalle/{{row.id}}">Volver al registro</a>
{% elif page=='auditoria' %}<table><tr><th>Registro</th><th>Integridad local</th></tr>{% for n,ok in checks %}<tr><td>{{n}}</td><td>{{'Correcta' if ok else 'Alteración detectada'}}</td></tr>{% endfor %}</table><p>Comprobación de las huellas y enlaces locales; no es una auditoría reglamentaria.</p>
{% elif page=='clientes' %}<table><tr><th>Identificador</th><th>Cliente ficticio</th></tr>{% for k,v in clients.items() %}<tr><td>{{k}}</td><td>{{v}}</td></tr>{% endfor %}</table>{% endif %}</article></main><footer>Administración360 EDU · Piloto local de un operador</footer></body></html>"""
def view(m,page,heading,**kw):
    if m not in MODES:abort(404)
    with LOCK:
        empresa=credential[2] if credential else None
        name,territory=empresa_info(empresa) if empresa else ("","Canarias")
        tax="IGIC" if territory=="Canarias" else "IVA"
        with closing(db()) as c:rows=c.execute("SELECT * FROM facturas WHERE empresa=? AND modo=? ORDER BY id DESC",(empresa,m)).fetchall()
        counts={k:sum(r["estado"]==k for r in rows) for k in ("Aceptada","Pendiente","Rechazada")}
        return render_template_string(PAGE,m=m,page=page,heading=heading,title=MODES[m][0],subtitle="Sede tributaria educativa" if m=="libre" else "Gestión empresarial · Ventas y comunicaciones",color="#173853" if m=="libre" else "#23534f",links=[("Inicio",""),("Emisión de facturas","nueva"),("Consulta de facturas","facturas"),("Cartera de clientes","gestion/clientes"),("Catálogo de artículos","gestion/articulos"),("Borradores y facturas multilínea","borradores"),("Comunicaciones","envios"),("Laboratorio de incidencias","incidencias"),("Auditoría","auditoria"),("Certificado","certificado")],empresa=empresa,nombre=name,tax=tax,prefix=MODES[m][2],rates=RATES[tax],default_rate="7" if tax=="IGIC" else "21",clients=CLIENTS,catalog=CATALOG,rows=rows,counts=counts,offline=offline,**kw)
def getrow(m,fid):
    with LOCK:
        if not credential:abort(403)
        with closing(db()) as c:r=c.execute("SELECT * FROM facturas WHERE id=? AND empresa=? AND modo=?",(fid,credential[2],m)).fetchone()
    if not r:abort(404)
    return r
@app.get("/")
def root():return redirect("/erp")
@app.get("/<m>")
@app.get("/<m>/")
def home(m):return view(m,"inicio","Menú principal")
@app.route("/<m>/certificado",methods=["GET","POST"])
def cert(m):
    if request.method=="POST":
        try:install_cert(request.files["p12"].read(),request.form["password"].encode());flash("Certificado educativo verificado.")
        except Exception:flash("No se pudo importar: compruebe contraseña, vigencia y autoridad educativa.")
        return redirect("/"+m+"/certificado")
    return view(m,"certificado","Configuración del certificado")
@app.post("/<m>/olvidar")
def forget(m):
    global credential
    with LOCK:credential=None
    return redirect("/"+m+"/certificado")
@app.route("/<m>/nueva",methods=["GET","POST"])
def nueva(m):
    if request.method=="POST":
        try:fid=emit(m,*[request.form.get(k,"") for k in ("client","product","qty","price","rate","kind")],sim_error=request.form.get("sim_error")=="1")
        except Exception:flash("No se pudo expedir. Revise certificado y datos del supuesto.");return redirect("/"+m+"/nueva")
        return redirect(f"/{m}/detalle/{fid}")
    return view(m,"nueva","Emisión de facturas")
@app.get("/<m>/facturas")
def facturas(m):return view(m,"facturas","Consulta de facturas")
@app.get("/<m>/clientes")
def clientes(m):return view(m,"clientes","Cartera de clientes")
@app.get("/<m>/envios")
def envios(m):return view(m,"envios","Cola de comunicaciones")
@app.post("/<m>/conexion")
def conexion(m):
    global offline
    with LOCK:offline=not offline
    return redirect("/"+m+"/envios")
@app.post("/<m>/procesar")
def procesar(m):process();return redirect("/"+m+"/envios")
@app.route("/<m>/incidencias",methods=["GET","POST"])
def incidentes(m):
    if m not in MODES:abort(404)
    with LOCK:
        if not credential:abort(403)
        e=credential[2];s=MODES[m][1]
        if request.method=="POST":
            action=request.form.get("action")
            if action=="clear":incidencias.clear(DATA,e,s)
            elif action=="arm" and request.form.get("case") in incidencias.CASES:incidencias.arm(DATA,e,s,request.form["case"])
            else:abort(400)
            return redirect(f"/{m}/incidencias")
        active,history=incidencias.status(DATA,e,s)
        return view(m,"incidencias","Consola de incidencias educativas",cases=incidencias.CASES,active=active,history=history)
@app.post("/<m>/reintentar/<int:fid>")
def retry_sim(m,fid):
    with LOCK:
        r=getrow(m,fid)
        if r["estado"]!="Rechazada" or not r["detalle"].startswith("EDU-SIM-RECHAZO "):abort(409)
        with tx() as c:
            c.execute("UPDATE facturas SET estado='Pendiente' WHERE id=?",(fid,))
            event(c,"REINTENTO_SIMULADO",fid,"Reenvío del XML original tras rechazo inducido")
        return redirect(f"/{m}/envios")
@app.get("/<m>/intentos/<int:fid>")
def attempts_view(m,fid):
    r=getrow(m,fid)
    with closing(db()) as c:attempts=c.execute("SELECT * FROM intentos_edu WHERE factura=? ORDER BY id",(fid,)).fetchall()
    return view(m,"intentos","Historial de remisiones",row=r,attempts=attempts)
@app.get("/<m>/auditoria")
def auditoria(m):
    with LOCK:checks=audit(credential[2],m) if credential else []
    return view(m,"auditoria","Comprobación de integridad",checks=checks)
@app.get("/<m>/detalle/<int:fid>")
def detalle(m,fid):
    r=getrow(m,fid);d=aeat.parse(r["xml"])
    if "IDOperacion" in d:return view(m,"operacion","Detalle de registro adicional",row=r,d=d,xml=r["xml"].decode(),response=r["respuesta"].decode() if r["respuesta"] else "Pendiente")
    return view(m,"detalle","Detalle de factura",row=r,d=d,multi=calculos.unpack(d["LineasEDU"],d["Impuesto"]) if "LineasEDU" in d else None,cotejo_link=documentos.cotejo_url(d),hash_text=aeat.hash_text(d),xml=r["xml"].decode(),response=r["respuesta"].decode() if r["respuesta"] else "Pendiente")
@app.route("/<m>/corregir/<int:fid>",methods=["GET","POST"])
def corregir(m,fid):
    r=getrow(m,fid);d=aeat.parse(r["xml"])
    if r["estado"]!="Aceptada" or d.get("TipoFactura") not in ("F1","F2"):abort(409)
    if request.method=="POST":
        if request.form.get("confirmar")!="on":abort(400)
        try:rid=operation(m,fid,request.form.get("kind",""))
        except (ValueError,PermissionError):flash("Operación incompatible o supuesto no preparado.");return redirect(f"/{m}/corregir/{fid}")
        return redirect(f"/{m}/detalle/{rid}")
    return view(m,"corregir","Anulación o subsanación",row=r,d=d)
@app.route("/<m>/rectificar/<int:fid>",methods=["GET","POST"])
def rectificar(m,fid):
    r=getrow(m,fid);d=aeat.parse(r["xml"])
    if "LineasEDU" in d:abort(409)
    if r["estado"]!="Aceptada" or d.get("TipoFactura") not in ("F1","F2"):abort(409)
    if request.method=="POST":
        try:rid=rectify(m,fid,request.form.get("kind",""),request.form.get("method",""),request.form.get("newbase",""))
        except (ValueError,PermissionError):flash("Revise los datos. Solo se permite una rectificación por original.");return redirect(f"/{m}/rectificar/{fid}")
        return redirect(f"/{m}/detalle/{rid}")
    return view(m,"rectificar","Expedir factura rectificativa",row=r,d=d)
@app.get("/<m>/pdf/<int:fid>")
def pdf(m,fid):
    r=getrow(m,fid)
    if "IDOperacion" in aeat.parse(r["xml"]):abort(404)
    name,_=empresa_info(r["empresa"])
    raw=documentos.invoice_pdf(r,name)
    return Response(raw,mimetype="application/pdf",headers={"Content-Disposition":"attachment; filename="+r["numero"]+".pdf"})
@app.get("/<m>/xml/<int:fid>")
@app.get("/<m>/respuesta/<int:fid>")
def download(m,fid):
    r=getrow(m,fid);is_response="/respuesta/" in request.path
    raw=r["respuesta"] if is_response else r["xml"]
    if raw is None:abort(404)
    return Response(raw,mimetype="application/xml",headers={"Content-Disposition":"attachment; filename="+r["numero"]+("-respuesta" if is_response else "")+".xml"})
gestion.register(sys.modules[__name__])
noverifactu.register(sys.modules[__name__])
inspeccion360.register(sys.modules[__name__])
if __name__=="__main__":
    os.umask(0o077);init();stop=threading.Event()
    threading.Thread(target=worker,args=(stop,),daemon=True).start()
    try:app.run(host="127.0.0.1",port=8767,debug=False,use_reloader=False)
    finally:stop.set()
