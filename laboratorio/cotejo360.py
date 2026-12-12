"""Coteja360 EDU: consulta de datos mínimos del receptor; exclusivamente local."""
import os, re, sqlite3
from pathlib import Path
from datetime import date
from contextlib import closing
from flask import Flask, request, render_template_string
from aeat360 import parse, validate, MONEY
DATA=Path(os.environ.get("EDU_DATA","./datos-edu")).resolve()
app=Flask(__name__)
app.config.update(TRUSTED_HOSTS=["127.0.0.1","localhost"])
PAGE="""<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Coteja360 EDU</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f6f8;color:#24374a;font:16px/1.5 Arial,sans-serif}header{background:#173853;color:white;padding:22px max(5%,18px)}h1{font-size:25px;margin:0}.warn{background:#fce8b5;text-align:center;padding:10px;font-weight:bold;font-size:13px}main{max-width:680px;margin:24px auto;padding:24px;background:white;border:1px solid #d5dce2}h2{font-size:22px;color:#173853}label{display:block;font-weight:bold;margin:13px 0}input{display:block;width:100%;padding:11px;border:1px solid #9aafbf;font:inherit}button{background:#245d84;color:white;border:0;padding:12px 20px;font:inherit;border-radius:4px}.result{border-left:5px solid #245d84;background:#edf5fa;padding:14px;margin-top:20px}.found{border-color:#21764d;background:#eaf6ed}dt{font-weight:bold}dd{margin:0 0 9px}footer{font-size:12px;text-align:center;padding:18px}@media(max-width:720px){main{margin:12px;padding:17px}}
body{background:white;color:#24374a}header{background:white;color:#193e65;display:flex;align-items:center;gap:16px;border-bottom:3px solid #176098}header .mark{background:#176098;color:white;font-size:21px;font-weight:bold;padding:12px;border-bottom:4px solid #d5aa45}header h1{font-size:25px}header p{margin:0}.warn{background:#ffedb9;color:#332800;font-size:13px;border-bottom:1px solid #e6ca82}main{min-width:0;max-width:780px;border-color:#cddbe5;border-radius:2px;box-shadow:none}h2,h3{color:#193e65}h2{font-size:25px;border-bottom:1px solid #d2e0ea;padding-bottom:10px}a{color:#176098}nav{background:#edf1f4;display:flex;flex-wrap:wrap;gap:12px}nav a{margin:0;padding:5px;text-decoration:none}input,select{max-width:100%;border:1px solid #aebdca;border-radius:2px}button{background:#176098;color:white;border:1px solid #176098;border-radius:3px}button:focus-visible,input:focus-visible,select:focus-visible,a:focus-visible{outline:3px solid #d5aa45;outline-offset:2px}table{table-layout:auto;overflow-wrap:anywhere}th{background:#176098;color:white}footer{background:#f1f4f6;border-top:1px solid #cbd6de;color:#40556a;padding:20px;text-align:center;font-size:13px}@media(max-width:750px){main{margin:10px;padding:12px}header{padding:12px}header h1{font-size:21px}table{font-size:12px}td,th{overflow-wrap:anywhere}}</style><header><div class="mark">T360</div><div><h1>Coteja360 EDU</h1><p>Sede tributaria educativa · Cotejo de facturas</p></div></header><div class="warn">SIMULACIÓN EDUCATIVA · SIN VALIDEZ FISCAL · NO INTRODUZCA DATOS REALES</div><main><small>Inicio / VERI*FACTU / Cotejo de facturas</small><h2>Cotejo de facturas VERI*FACTU</h2><p>Introduzca los datos educativos que figuran en el documento o acceda desde su QR.</p><form method="get" action="/cotejo"><label>Identificador del emisor<input name="nif" maxlength="24" value="{{nif}}" placeholder="EMP-EDU-0001" required></label><label>Número y serie<input name="numserie" maxlength="40" value="{{numserie}}" required></label><label>Fecha de expedición<input type="date" name="fecha" value="{{fecha}}" required></label><label>Importe total (EUR)<input name="importe" value="{{importe}}" inputmode="decimal" maxlength="14" placeholder="1070.00" required></label><button>Comprobar factura</button></form>{% if state %}<div class="result {{'found' if state=='found' else ''}}" role="status"><h2>{{title}}</h2><p>{{message}}</p>{% if state=='found' %}<dl><dt>Emisor educativo</dt><dd>{{nif}}</dd><dt>Factura</dt><dd>{{numserie}}</dd><dt>Fecha</dt><dd>{{fecha}}</dd><dt>Importe</dt><dd>{{importe}} EUR</dd></dl>{% endif %}</div>{% endif %}</main><footer>Servicio independiente de formación. No afiliado a la AEAT. El cotejo no acredita una operación real.</footer></html>"""
def lookup(nif,numserie,fecha,importe):
    if not re.fullmatch(r"EMP-EDU-[A-Z0-9]{4,16}",nif) or not re.fullmatch(r"[A-Z0-9/-]{1,40}",numserie) or not MONEY.fullmatch(importe):return "invalid"
    try:
        if date.fromisoformat(fecha).isoformat()!=fecha:return "invalid"
    except ValueError:return "invalid"
    path=DATA/"aeat.sqlite"
    if not path.is_file():return "unavailable"
    try:
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=3)) as c:
            r=c.execute("SELECT xml FROM registros WHERE empresa=? AND numero=? AND fecha=?",(nif,numserie,fecha)).fetchone()
            ops=c.execute("SELECT xml FROM registros WHERE empresa=? AND numero LIKE 'OP-EDU-%' AND fecha=?",(nif,fecha)).fetchall()
        if not r:return "missing"
        d=parse(r[0]);validate(d)
        if "IDOperacion" in d or not (d["IDEmisorFactura"]==nif and d["NumSerieFactura"]==numserie and d["FechaExpedicionFactura"]==fecha and d["ImporteTotal"]==importe):return "missing"
        for row in ops:
            p=parse(row[0]);validate(p)
            if p.get("TipoOperacion")=="Anulacion" and p["NumSerieFactura"]==numserie and p["Sistema"]==d["Sistema"]:return "annulled"
        return "found"
    except Exception:return "unavailable"
@app.get("/sede")
def sede():
    return render_template_string("""<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AEAT360 EDU · Sede tributaria</title><style>*{box-sizing:border-box}body{margin:0;color:#253749;background:white;font:16px/1.5 Arial,sans-serif}.warn{background:#ffedb9;color:#332800;text-align:center;padding:9px;font-weight:bold;font-size:13px}header{padding:24px max(5%,18px);display:flex;align-items:center;gap:18px;border-bottom:3px solid #176098}header strong{display:block;color:#193e65;font-size:30px}header p{margin:0;color:#455d71}.mark{background:#176098;color:white;font-size:24px;font-weight:bold;padding:14px;border-bottom:4px solid #d5aa45}nav{background:#edf1f4;padding:12px 5%;color:#35516b}main{max-width:1160px;margin:auto;padding:24px}h1{font-size:30px;color:#193e65;font-weight:600}h2{font-size:20px;margin:0;padding:12px 16px;background:#edf2f5;border-bottom:1px solid #ccd9e3}section{border:1px solid #ccd9e3}section div{padding:14px 16px}a{color:#145c94}a:focus-visible{outline:3px solid #d5aa45}.columns{display:grid;grid-template-columns:1fr 1fr;gap:22px}li{margin:10px 0}.notice{background:#edf5fa;border-left:4px solid #176098;padding:14px;margin:20px 0}footer{background:#f1f4f6;padding:24px;text-align:center;color:#455d71;font-size:13px}@media(max-width:750px){.columns{grid-template-columns:1fr}header strong{font-size:23px}main{padding:15px}}</style><div class="warn">SIMULACIÓN EDUCATIVA · SIN VALIDEZ FISCAL · NO INTRODUZCA DATOS REALES</div><header><span class="mark">T360</span><div><strong>AEAT360 EDU</strong><p>Sede tributaria de formación · Administración360 EDU</p></div></header><nav>Inicio / Información y gestiones / VERI*FACTU</nav><main><h1>Sistemas informáticos de facturación y VERI*FACTU</h1><p>Entorno didáctico local para practicar la emisión, remisión y comprobación de registros de facturación. No conectado a la Agencia Tributaria real.</p><div class="columns"><section><h2>Gestiones</h2><div><ul><li><a href="http://127.0.0.1:8767/libre">Acceso a la aplicación gratuita de facturación educativa</a></li><li><a href="/cotejo">Cotejo de facturas</a></li><li><a href="http://127.0.0.1:8767/inspeccion">Inspección de expedientes de práctica</a></li></ul></div></section><section><h2>Herramientas del laboratorio</h2><div><ul><li><a href="http://127.0.0.1:8767/erp">Sistema empresarial VERI*FACTU</a></li><li><a href="http://127.0.0.1:8767/erp/envios">Comunicaciones y registros remitidos</a></li><li><a href="http://127.0.0.1:8767/no-vf">Archivo local NO VERI*FACTU</a></li></ul></div></section></div><p class="notice">Para emitir facturas, obtenga primero un certificado exclusivamente educativo en <a href="http://127.0.0.1:8765/">Certifica360 EDU</a>. Las consultas de comunicaciones muestran los registros y respuestas del programa emisor; el receptor técnico utiliza TLS mutuo.</p></main><footer>Administración360 EDU · Servicio de formación independiente · No afiliado a la AEAT</footer></html>""")
@app.get("/")
@app.get("/cotejo")
def cotejo():
    vals={k:request.args.get(k,"")[:80] for k in ("nif","numserie","fecha","importe")}
    state=lookup(**vals) if request.args else ""
    results={"annulled":("Registro anulado","El alta original existe y consta una anulación aceptada en el laboratorio."),"found":("Factura localizada","Existe un registro aceptado con estos datos en AEAT360 EDU."),"missing":("Registro no localizado","No consta un registro aceptado que coincida. Puede estar pendiente, rechazado o contener datos de consulta incorrectos."),"invalid":("Datos de consulta incorrectos","Revise el identificador educativo, número, fecha e importe."),"unavailable":("Servicio no disponible","No se puede consultar el receptor educativo en este momento."),"":("","")}
    title,message=results[state]
    return render_template_string(PAGE,state=state,title=title,message=message,**vals)
@app.after_request
def headers(r):
    r.headers["Cache-Control"]="no-store";r.headers["X-Content-Type-Options"]="nosniff"
    r.headers["Content-Security-Policy"]="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    return r
if __name__=="__main__":
    app.run(host="127.0.0.1",port=8768,debug=False,use_reloader=False)
