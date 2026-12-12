"""Cliente educativo: prepara XML local, envía por mTLS, conserva el fichero para reintentos."""
import argparse, getpass, http.client, ssl, tempfile, os
from pathlib import Path
from datetime import datetime, date
from decimal import Decimal, ROUND_HALF_UP
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.serialization import pkcs12
from aeat360 import envelope, hash_record, validate, parse, DATA

def prepare(empresa,numero,sistema,base,tipo,impuesto,anterior=""):
    b=Decimal(base).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
    q=(b*Decimal(tipo)/100).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
    d={"IDEmisorFactura":empresa,"NumSerieFactura":numero,"FechaExpedicionFactura":date.today().isoformat(),
       "TipoFactura":"F1","CuotaTotal":str(q),"ImporteTotal":str(b+q),"Huella":anterior,
       "FechaHoraHusoGenRegistro":datetime.now().astimezone().isoformat(timespec="seconds"),
       "Sistema":sistema,"Base":str(b),"Impuesto":impuesto,"TipoImpositivo":tipo}
    d["HuellaRegistro"]=hash_record(d);validate(d)
    return envelope("RegistroAlta",d)
def send(raw,p12,password,server_cert,port=8766,path="/soap/edu"):
    key,cert,chain=pkcs12.load_key_and_certificates(p12,password)
    if not key or not cert: raise ValueError("P12 incompleto")
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.load_verify_locations(cafile=str(server_cert))
    with tempfile.TemporaryDirectory() as tmp:
        kp,cp=Path(tmp)/"key.pem",Path(tmp)/"cert.pem"
        secret=os.urandom(24).hex().encode()
        kp.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(secret)))
        cp.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        ctx.load_cert_chain(str(cp),str(kp),password=secret)
        conn=http.client.HTTPSConnection("127.0.0.1",port,context=ctx,timeout=10)
        try:
            if path=="/registros": conn.request("GET",path)
            else: conn.request("POST","/soap/edu",body=raw,headers={"Content-Type":"text/xml; charset=utf-8"})
            r=conn.getresponse();return r.status,r.read(1024*1024)
        finally: conn.close()
def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("preparar");a.add_argument("archivo");a.add_argument("--empresa",default="EMP-EDU-0001");a.add_argument("--numero",required=True);a.add_argument("--sistema",default="SIF-EDU-1");a.add_argument("--base",default="1000.00");a.add_argument("--tipo",default="7");a.add_argument("--impuesto",choices=["IGIC","IVA"],default="IGIC");a.add_argument("--anterior",default="")
    for name in ("enviar","consultar"):
        a=sub.add_parser(name);a.add_argument("--p12",default="certificado-edu.p12");a.add_argument("--servidor",default=str(DATA/"aeat-server.pem"))
        a.add_argument("archivo")
    a=p.parse_args()
    if a.cmd=="preparar":
        raw=prepare(a.empresa,a.numero,a.sistema,a.base,a.tipo,a.impuesto,a.anterior)
        with open(a.archivo,"xb") as f:f.write(raw)
        print("Huella:",parse(raw)["HuellaRegistro"]);return
    raw=Path(a.archivo).read_bytes() if a.cmd=="enviar" else b""
    status,response=send(raw,Path(a.p12).read_bytes(),getpass.getpass("Contraseña P12 educativo: ").encode(),a.servidor,path="/registros" if a.cmd=="consultar" else "/soap/edu")
    if a.cmd=="consultar":
        if status!=200:raise SystemExit(response.decode())
        with open(a.archivo,"xb") as f:f.write(response)
        print("Consulta guardada:",a.archivo)
    else:
        print("HTTP",status);print(response.decode())
if __name__=="__main__":
    os.umask(0o077);main()
