"""Gestión comercial educativa. Integración local con facturacion.py."""
import re,json
from contextlib import closing
from datetime import datetime
from flask import request, session, abort, redirect, flash, render_template_string
from cryptography.hazmat.primitives.serialization import pkcs12,Encoding
import calculos,aeat360 as aeat

def schema(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS clientes_edu(empresa TEXT,codigo TEXT,nombre TEXT NOT NULL,PRIMARY KEY(empresa,codigo));
    CREATE TABLE IF NOT EXISTS articulos_edu(empresa TEXT,codigo TEXT,nombre TEXT NOT NULL,precio TEXT NOT NULL,tipo TEXT NOT NULL,PRIMARY KEY(empresa,codigo));
    CREATE TABLE IF NOT EXISTS borradores_edu(id INTEGER PRIMARY KEY,empresa TEXT NOT NULL,modo TEXT NOT NULL,cliente TEXT NOT NULL,tipo TEXT NOT NULL,lineas TEXT NOT NULL,estado TEXT NOT NULL DEFAULT 'Borrador',factura INTEGER);
    """)
def company(f):
    if not f.credential:abort(403)
    e=f.credential[2];name,territory=f.empresa_info(e)
    return e,name,"IGIC" if territory=="Canarias" else "IVA"
def seed(f,c,e,tax):
    for k,v in f.CLIENTS.items():c.execute("INSERT OR IGNORE INTO clientes_edu VALUES (?,?,?)",(e,k,v))
    for k,v in f.CATALOG.items():c.execute("INSERT OR IGNORE INTO articulos_edu VALUES (?,?,?,?,?)",(e,k,v,"1000.00" if k=="S01" else "50.00","7" if tax=="IGIC" else "21"))
def valid_name(s):
    if not re.fullmatch(r"[\w .,/-]{1,70}",s):raise ValueError("Nombre no válido")
    return s
def save_master(f,kind,code,name,price="",rate=""):
    with f.LOCK:
        e,_,tax=company(f)
        if not re.fullmatch(r"[A-Z0-9-]{1,24}",code):raise ValueError("Código")
        valid_name(name)
        with f.tx() as c:
            seed(f,c,e,tax)
            if kind=="clientes":
                if "EDU" not in name.upper():raise ValueError("Utilice una identidad ficticia EDU")
                c.execute("INSERT INTO clientes_edu VALUES (?,?,?) ON CONFLICT(empresa,codigo) DO UPDATE SET nombre=excluded.nombre",(e,code,name))
            elif kind=="articulos":
                calculos.calculate([{"concepto":name,"cantidad":"1","precio":price,"descuento":"0","tipo":rate}],tax)
                c.execute("INSERT INTO articulos_edu VALUES (?,?,?,?,?) ON CONFLICT(empresa,codigo) DO UPDATE SET nombre=excluded.nombre,precio=excluded.precio,tipo=excluded.tipo",(e,code,name,price,rate))
            else:raise ValueError("Catálogo")
def save_draft(f,m,client,kind,lines,did=None):
    if m not in f.MODES or kind not in ("F1","F2") or (m=="libre" and kind!="F1"):raise ValueError("Tipo")
    with f.LOCK:
        e,_,tax=company(f);calculos.calculate(lines,tax)
        with f.tx() as c:
            c.execute("BEGIN IMMEDIATE");seed(f,c,e,tax)
            if kind=="F1" and not c.execute("SELECT 1 FROM clientes_edu WHERE empresa=? AND codigo=?",(e,client)).fetchone():raise ValueError("Cliente")
            if did is None:
                return c.execute("INSERT INTO borradores_edu(empresa,modo,cliente,tipo,lineas) VALUES (?,?,?,?,?)",(e,m,client,kind,calculos.pack(lines))).lastrowid
            if c.execute("UPDATE borradores_edu SET cliente=?,tipo=?,lineas=? WHERE id=? AND empresa=? AND modo=? AND estado='Borrador'",(client,kind,calculos.pack(lines),did,e,m)).rowcount!=1:raise ValueError("Borrador no editable")
            return did
def issue(f,m,did):
    if m not in f.MODES:raise ValueError("Modo")
    with f.LOCK:
        e,_,tax=company(f)
        raw,pw,_,_=f.credential;_,cert,_=pkcs12.load_key_and_certificates(raw,pw)
        aeat.authenticate(cert.public_bytes(Encoding.DER))
        _,system,prefix=f.MODES[m]
        with f.tx() as c:
            c.execute("BEGIN IMMEDIATE")
            draft=c.execute("SELECT * FROM borradores_edu WHERE id=? AND empresa=? AND modo=?",(did,e,m)).fetchone()
            if not draft:raise ValueError("Borrador")
            if draft["estado"]=="Expedido":return draft["factura"]
            client=c.execute("SELECT nombre FROM clientes_edu WHERE empresa=? AND codigo=?",(e,draft["cliente"])).fetchone()
            if draft["tipo"]=="F1" and not client:raise ValueError("Cliente")
            name=client[0] if draft["tipo"]=="F1" else "Consumidor final EDU"
            totals=calculos.unpack(draft["lineas"],tax)
            last=c.execute("SELECT huella FROM facturas WHERE empresa=? AND modo=? ORDER BY id DESC LIMIT 1",(e,m)).fetchone()
            seq=c.execute("SELECT numero FROM facturas WHERE empresa=? AND modo=? AND numero LIKE ? ORDER BY id DESC LIMIT 1",(e,m,prefix+"-EDU-%")).fetchone()
            numero=f"{prefix}-EDU-{(int(seq['numero'].split('-')[-1])+1 if seq else 1):06d}"
            d={"IDEmisorFactura":e,"NumSerieFactura":numero,"FechaExpedicionFactura":datetime.now().date().isoformat(),"TipoFactura":draft["tipo"],"CuotaTotal":totals["cuota"],"ImporteTotal":totals["total"],"Huella":last["huella"] if last else "","FechaHoraHusoGenRegistro":datetime.now().astimezone().isoformat(timespec="seconds"),"Sistema":system,"Base":totals["base"],"Impuesto":tax,"TipoImpositivo":"0","LineasEDU":draft["lineas"],"ClienteEDU":name}
            d["HuellaRegistro"]=aeat.hash_record(d);aeat.validate(d)
            xml=aeat.envelope("RegistroAlta",d)
            fid=c.execute("INSERT INTO facturas(empresa,modo,numero,cliente,concepto,cantidad,precio,xml,huella,estado,creado) VALUES (?,?,?,?,?,?,?,?,?,'Pendiente',?)",(e,m,numero,name,"Factura multilínea",len(totals["lineas"]),totals["base"],xml,d["HuellaRegistro"],f.now())).lastrowid
            c.execute("UPDATE borradores_edu SET estado='Expedido',factura=? WHERE id=?",(fid,did));f.event(c,"EXPEDICION",fid,numero)
            return fid

PAGE="""<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{{heading}} · EDU</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f6f8;color:#24374a;font:14px/1.5 Arial,sans-serif}header{background:{{color}};color:white;padding:18px 4%}header h1{margin:0;font-size:23px}.warn{background:#fce8b5;padding:8px;text-align:center;font-weight:bold}nav{background:white;padding:12px 4%;border-bottom:1px solid #ccd7e0}a{color:{{color}}}nav a{margin-right:18px}main{max-width:1250px;margin:20px auto;background:white;padding:22px;border:1px solid #ccd7e0}h2,h3{color:{{color}}}label{display:block;font-weight:bold;margin:8px 0}input,select{width:100%;padding:8px;border:1px solid #9aafbf;font:inherit}button{background:{{color}};color:white;border:0;border-radius:4px;padding:10px 16px;font:inherit;cursor:pointer;margin:8px 5px 8px 0}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:8px;border-bottom:1px solid #dce5ec}th{background:#e8f0f6}.info{background:#edf5fa;border-left:4px solid {{color}};padding:12px;margin:12px 0}.scroll{overflow-x:auto}.lines{min-width:780px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}.total{text-align:right;font-size:20px;font-weight:bold}footer{text-align:center;padding:20px}
body{background:white;color:#24374a}header{background:white;color:#193e65;display:flex;align-items:center;gap:16px;border-bottom:3px solid #176098}header .mark{background:#176098;color:white;font-size:21px;font-weight:bold;padding:12px;border-bottom:4px solid #d5aa45}header h1{font-size:25px}header p{margin:0}.warn{background:#ffedb9;color:#332800;font-size:13px;border-bottom:1px solid #e6ca82}main{min-width:0;max-width:1250px;border-color:#cddbe5;border-radius:2px;box-shadow:none}h2,h3{color:#193e65}h2{font-size:25px;border-bottom:1px solid #d2e0ea;padding-bottom:10px}a{color:#176098}nav{background:#edf1f4;display:flex;flex-wrap:wrap;gap:12px}nav a{margin:0;padding:5px;text-decoration:none}input,select{max-width:100%;border:1px solid #aebdca;border-radius:2px}button{background:#176098;color:white;border:1px solid #176098;border-radius:3px}button:focus-visible,input:focus-visible,select:focus-visible,a:focus-visible{outline:3px solid #d5aa45;outline-offset:2px}table{table-layout:auto;overflow-wrap:anywhere}th{background:#176098;color:white}footer{background:#f1f4f6;border-top:1px solid #cbd6de;color:#40556a;padding:20px;text-align:center;font-size:13px}@media(max-width:750px){main{margin:10px;padding:12px}header{padding:12px}header h1{font-size:21px}table{font-size:12px}td,th{overflow-wrap:anywhere}}</style><header><div class="mark">{{"V360" if m=="erp" else "T360"}}</div><div><h1>{{title}}</h1><p>{{name}} · {{tax}}</p></div></header><div class="warn">SIMULACIÓN EDUCATIVA · SIN VALIDEZ FISCAL · SOLO DATOS FICTICIOS</div><nav><a href="/{{m}}">Inicio</a><a href="/{{m}}/gestion/clientes">Clientes</a><a href="/{{m}}/gestion/articulos">Artículos</a><a href="/{{m}}/borradores">Borradores</a><a href="/{{m}}/facturas">Facturas</a><a href="/{{m}}/envios">Comunicaciones</a></nav><main><small>Inicio / Gestión comercial / {{heading}}</small><h2>{{heading}}</h2>{% for msg in get_flashed_messages() %}<div class="info">{{msg}}</div>{% endfor %}
{% if page=='master' %}<form method="post"><input type="hidden" name="csrf" value="{{session.csrf}}"><div class="grid"><label>Código<input name="code" required maxlength="24"></label><label>Nombre ficticio<input name="name" required maxlength="70"></label>{% if kind=='articulos' %}<label>Precio EUR<input name="price" type="number" step=".01" min="0" required></label><label>Tipo {{tax}}<select name="rate">{% for rate in rates %}<option>{{rate}}</option>{% endfor %}</select></label>{% endif %}</div><button>Guardar alta o modificación por código</button></form><table><tr><th>Código</th><th>Nombre</th>{% if kind=='articulos' %}<th>Precio</th><th>Tipo</th>{% endif %}</tr>{% for r in rows %}<tr><td>{{r.codigo}}</td><td>{{r.nombre}}</td>{% if kind=='articulos' %}<td>{{r.precio}}</td><td>{{r.tipo}} %</td>{% endif %}</tr>{% endfor %}</table>
{% elif page=='list' %}<p><a href="/{{m}}/borrador/nuevo">Nuevo borrador / presupuesto de trabajo</a></p><table><tr><th>Referencia interna</th><th>Tipo</th><th>Estado</th><th>Acción</th></tr>{% for r in rows %}<tr><td>B-EDU-{{r.id}}</td><td>{{r.tipo}}</td><td>{{r.estado}}</td><td>{% if r.estado=='Borrador' %}<a href="/{{m}}/borrador/{{r.id}}">Editar</a>{% else %}<a href="/{{m}}/detalle/{{r.factura}}">Ver factura</a>{% endif %}</td></tr>{% endfor %}</table>
{% elif page=='draft' %}<div class="info">El borrador no tiene número de factura, huella ni remisión. Guardar para revisar los importes antes de expedir.</div><form method="post"><input type="hidden" name="csrf" value="{{session.csrf}}"><div class="grid"><label>Cliente<select name="client">{% for r in clients %}<option value="{{r.codigo}}" {{'selected' if client==r.codigo else ''}}>{{r.nombre}}</option>{% endfor %}</select></label><label>Tipo<select name="kind"><option value="F1">Completa</option>{% if m=='erp' %}<option value="F2" {{'selected' if kind=='F2' else ''}}>Simplificada</option>{% endif %}</select></label></div><div class="scroll"><table class="lines"><tr><th>Concepto o artículo</th><th>Cantidad</th><th>Precio EUR</th><th>Descuento %</th><th>{{tax}} %</th></tr>{% for l in lines %}<tr><td><input name="concepto" value="{{l.concepto}}" maxlength="70" list="catalog"></td><td><input name="cantidad" value="{{l.cantidad}}" type="number" min="0" step=".001"></td><td><input name="precio" value="{{l.precio}}" type="number" min="0" step=".01"></td><td><input name="descuento" value="{{l.descuento}}" type="number" min="0" max="100" step=".01"></td><td><select name="tipo">{% for rate in rates %}<option {{'selected' if rate==l.tipo else ''}}>{{rate}}</option>{% endfor %}</select></td></tr>{% endfor %}</table></div><datalist id="catalog">{% for a in articles %}<option value="{{a.nombre}}">{{a.codigo}} | {{a.precio}} EUR | {{a.tipo}} %</option>{% endfor %}</datalist><button>Guardar y calcular</button></form>{% if totals %}<h3>Desglose de impuestos</h3><table><tr><th>Tipo</th><th>Base</th><th>Cuota</th></tr>{% for g in totals.desglose %}<tr><td>{{g.tipo}} %</td><td>{{g.base}} €</td><td>{{g.cuota}} €</td></tr>{% endfor %}</table><p class="total">Total: {{totals.total}} €</p><form method="post" action="/{{m}}/borrador/{{did}}/expedir"><input type="hidden" name="csrf" value="{{session.csrf}}"><label><input style="width:auto" type="checkbox" name="confirmar" required> Confirmo los importes del borrador guardado. La expedición es definitiva.</label><button>Expedir factura</button></form>{% endif %}
{% endif %}</main><footer>Administración360 EDU · Gestión comercial local</footer></html>"""
def register(f):
    app=f.app
    def render(m,page,heading,**kw):
        if m not in f.MODES:abort(404)
        e,name,tax=company(f)
        return render_template_string(PAGE,m=m,page=page,heading=heading,title=f.MODES[m][0],name=name,tax=tax,rates=calculos.RATES[tax],color="#23534f" if m=="erp" else "#173853",**kw)
    @app.route("/<m>/gestion/<kind>",methods=["GET","POST"])
    def master(m,kind):
        if m not in f.MODES or kind not in ("clientes","articulos"):abort(404)
        if request.method=="POST":
            try:save_master(f,kind,request.form.get("code",""),request.form.get("name",""),request.form.get("price",""),request.form.get("rate",""));flash("Datos guardados.")
            except ValueError:flash("Revise los campos y utilice datos ficticios EDU.")
            return redirect(f"/{m}/gestion/{kind}")
        with f.LOCK:
            e,_,tax=company(f)
            with f.tx() as c:
                seed(f,c,e,tax)
                rows=c.execute("SELECT * FROM "+("clientes_edu" if kind=="clientes" else "articulos_edu")+" WHERE empresa=? ORDER BY codigo",(e,)).fetchall()
            return render(m,"master","Cartera de clientes" if kind=="clientes" else "Catálogo de artículos",kind=kind,rows=rows)
    @app.get("/<m>/borradores")
    def drafts(m):
        with f.LOCK:
            e,_,_=company(f)
            with closing(f.db()) as c:rows=c.execute("SELECT * FROM borradores_edu WHERE empresa=? AND modo=? ORDER BY id DESC",(e,m)).fetchall()
            return render(m,"list","Borradores",rows=rows)
    @app.route("/<m>/borrador/nuevo",methods=["GET","POST"])
    @app.route("/<m>/borrador/<int:did>",methods=["GET","POST"])
    def draft(m,did=None):
        if m not in f.MODES:abort(404)
        with f.LOCK:
            e,_,tax=company(f)
            if request.method=="POST":
                columns=[request.form.getlist(k) for k in ("concepto","cantidad","precio","descuento","tipo")]
                if any(len(x)!=10 for x in columns):abort(400)
                lines=[dict(zip(("concepto","cantidad","precio","descuento","tipo"),x)) for x in zip(*columns) if x[0].strip()]
                try:ident=save_draft(f,m,request.form.get("client",""),request.form.get("kind",""),lines,did)
                except ValueError:flash("Revise las líneas y el cliente.");return redirect(request.path)
                return redirect(f"/{m}/borrador/{ident}")
            with f.tx() as c:
                seed(f,c,e,tax)
                clients=c.execute("SELECT * FROM clientes_edu WHERE empresa=? ORDER BY codigo",(e,)).fetchall()
                articles=c.execute("SELECT * FROM articulos_edu WHERE empresa=? ORDER BY codigo",(e,)).fetchall()
                r=c.execute("SELECT * FROM borradores_edu WHERE id=? AND empresa=? AND modo=?",(did,e,m)).fetchone() if did else None
            if did and not r:abort(404)
            if r and r["estado"]=="Expedido":return redirect(f"/{m}/detalle/{r['factura']}")
            lines=json.loads(r["lineas"]) if r else []
            totals=calculos.calculate(lines,tax) if r else None
            blank={"concepto":"","cantidad":"1","precio":"0.00","descuento":"0","tipo":"7" if tax=="IGIC" else "21"}
            return render(m,"draft","Preparar factura multilínea",lines=lines+[blank]*(10-len(lines)),clients=clients,articles=articles,client=r["cliente"] if r else "",kind=r["tipo"] if r else "F1",totals=totals,did=did)
    @app.post("/<m>/borrador/<int:did>/expedir")
    def issue_route(m,did):
        if request.form.get("confirmar")!="on":abort(400)
        try:fid=issue(f,m,did)
        except (ValueError,PermissionError):flash("No se pudo expedir. Compruebe los datos y el certificado.");return redirect(f"/{m}/borrador/{did}")
        return redirect(f"/{m}/detalle/{fid}")
