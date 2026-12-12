import io, os, tempfile, threading, unittest
from pathlib import Path
from unittest.mock import patch
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID
import app as lab
import aeat360 as aeat
import facturacion as f
import envio
import cotejo360 as cotejo
import documentos
import gestion, calculos
import incidencias
import noverifactu as nv
import inspeccion360 as insp
import zipfile
from urllib.parse import urlparse, parse_qs

class Billing(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.old=(lab.DATA,aeat.DATA,f.DATA,cotejo.DATA,os.environ.get("EDU_CA_PASSWORD"))
        lab.DATA=aeat.DATA=f.DATA=cotejo.DATA=Path(self.temp.name)
        os.environ["EDU_CA_PASSWORD"]="educativo-solo-pruebas-123"
        lab.init();_,ca=lab.ca()
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        csr=x509.CertificateSigningRequestBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"SOLICITUD EDU")])).sign(key,hashes.SHA256()).public_bytes(serialization.Encoding.PEM)
        with lab.tx() as c:
            c.execute("INSERT INTO solicitudes(id,empresa,tipo,csr,estado,creado) VALUES (?,?,?,?,?,?)",("SOL-EDU-TEST","EMP-EDU-0001","representante",csr,"Acreditado",lab.now().isoformat()))
            cert=lab.issue(c,lab.getrow(c,"SOL-EDU-TEST"))
        self.pw=b"password-edu"
        self.p12=pkcs12.serialize_key_and_certificates(b"EDU",key,cert,[ca],serialization.BestAvailableEncryption(self.pw))
        self.server=aeat.server(port=0)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.send=envio.send
        self.patcher=patch.object(envio,"send",side_effect=lambda *a,**k:self.send(*a,port=self.server.server_port,**k));self.patcher.start()
        f.credential=None;f.offline=False;f.init()
        f.app.config["TESTING"]=True
        self.client=f.app.test_client();self.client.get("/erp")
        with self.client.session_transaction() as s:self.csrf=s["csrf"]
    def tearDown(self):
        self.patcher.stop();self.server.shutdown();self.server.server_close();self.thread.join()
        f.credential=None;f.offline=False
        lab.DATA,aeat.DATA,f.DATA,cotejo.DATA,old=self.old
        if old is None:os.environ.pop("EDU_CA_PASSWORD",None)
        else:os.environ["EDU_CA_PASSWORD"]=old
        self.temp.cleanup()
    def post(self,url,**data):return self.client.post(url,data={"csrf":self.csrf,**data})
    def rows(self):
        with f.tx() as c:return c.execute("SELECT * FROM facturas ORDER BY id").fetchall()
    def test_graphical_cycle(self):
        self.assertEqual(self.post("/erp/certificado",p12=(io.BytesIO(self.p12),"edu.p12"),password=self.pw.decode()).status_code,302)
        self.assertIsNotNone(f.credential)
        self.assertIn(b"Emisi",self.client.get("/erp/nueva").data)
        f.offline=True
        for mode,kind in [("erp","F1"),("erp","F2"),("libre","F1")]:
            r=self.post("/"+mode+"/nueva",client="CLI-EDU-01",product="S01",qty="1",price="1000.00",rate="7",kind=kind)
            self.assertIn("/detalle/",r.location)
            self.assertEqual(self.client.get(r.location).status_code,200)
        self.assertEqual(len(self.rows()),3)
        f.process();self.assertTrue(all(r["estado"]=="Pendiente" for r in self.rows()))
        f.offline=False;f.process()
        self.assertTrue(all(r["estado"]=="Aceptada" for r in self.rows()))
        r1,r2,r3=self.rows()
        self.assertEqual(aeat.parse(r2["xml"])["Huella"],r1["huella"])
        self.assertEqual(aeat.parse(r3["xml"])["Huella"],"")
        self.assertEqual(aeat.parse(r1["xml"])["ImporteTotal"],"1070.00")
        self.assertTrue(all(ok for _,ok in f.audit("EMP-EDU-0001","erp")))
        self.assertEqual(self.client.get("/erp/xml/"+str(r1["id"])).data,r1["xml"])
        self.assertEqual(self.client.get("/libre/xml/"+str(r1["id"])).status_code,404)
        self.assertEqual(self.client.get("/erp/respuesta/"+str(r1["id"])).status_code,200)
        self.assertEqual(self.client.get("/erp/auditoria").status_code,200)
        self.assertEqual(self.client.get("/erp/clientes").status_code,200)
        self.assertEqual(self.client.get("/libre/envios").status_code,200)
        with self.assertRaises(ValueError):f.emit("libre","CLI-EDU-01","S01","1","1.00","7","F2")
        with lab.tx() as c:c.execute("UPDATE solicitudes SET estado='Revocado',revocado=? WHERE id=?",(lab.now().isoformat(),"SOL-EDU-TEST"))
        with self.assertRaises(PermissionError):f.emit("erp","CLI-EDU-01","S01","1","1.00","7","F1")
    def test_pdf_cotejo(self):
        f.install_cert(self.p12,self.pw)
        f.offline=True
        fid=f.emit("erp","CLI-EDU-01","S01","1","1000.00","7","F1")
        row=self.rows()[0]
        d=aeat.parse(row["xml"])
        link=documentos.cotejo_url(d)
        args={k:v[0] for k,v in parse_qs(urlparse(link).query).items()}
        self.assertEqual(urlparse(link).hostname,"127.0.0.1")
        self.assertEqual(cotejo.lookup(**args),"missing")
        pdf=self.client.get("/erp/pdf/"+str(fid))
        self.assertEqual(pdf.status_code,200)
        self.assertTrue(pdf.data.startswith(b"%PDF-"))
        self.assertIn(b"127.0.0.1:8768/cotejo",pdf.data)
        self.assertEqual(self.client.get("/libre/pdf/"+str(fid)).status_code,404)
        self.assertIn(b"Descargar factura PDF",self.client.get("/erp/detalle/"+str(fid)).data)
        f.offline=False;f.process()
        self.assertEqual(cotejo.lookup(**args),"found")
        self.assertEqual(cotejo.lookup(**{**args,"importe":"1071.00"}),"missing")
        self.assertEqual(cotejo.lookup(**{**args,"nif":"REAL"}),"invalid")
        result=cotejo.app.test_client().get("/cotejo",query_string=args)
        self.assertIn(b"Factura localizada",result.data)
        self.assertNotIn(b"Comercial Insular",result.data)
        self.assertNotIn(b"Servicios administrativos",result.data)
        f.credential=None
        self.assertEqual(self.client.get("/erp/pdf/"+str(fid)).status_code,403)
    def test_rectificativas(self):
        f.install_cert(self.p12,self.pw)
        fid=f.emit("erp","CLI-EDU-01","S01","1","1000.00","7","F1")
        with self.assertRaises(ValueError):f.rectify("erp",fid,"R1","I","800.00")
        f.process();old=self.rows()[0]["xml"]
        self.assertEqual(self.client.get("/erp/rectificar/"+str(fid)).status_code,200)
        r=self.post("/erp/rectificar/"+str(fid),kind="R1",method="I",newbase="800.00")
        self.assertIn("/detalle/",r.location)
        f.process()
        o,rect=self.rows()
        self.assertEqual(o["xml"],old)
        self.assertEqual(rect["estado"],"Aceptada")
        d=aeat.parse(rect["xml"])
        self.assertEqual((d["Base"],d["CuotaTotal"],d["ImporteTotal"]),("-200.00","-14.00","-214.00"))
        self.assertEqual(d["Huella"],o["huella"])
        self.assertEqual(rect["numero"],"V-R-EDU-000001")
        self.assertEqual(self.client.get("/erp/pdf/"+str(rect["id"])).status_code,200)
        args={k:v[0] for k,v in parse_qs(urlparse(documentos.cotejo_url(d)).query).items()}
        self.assertEqual(cotejo.lookup(**args),"found")
        with self.assertRaises(ValueError):f.rectify("erp",fid,"R1","S","700.00")
        fid2=f.emit("erp","CLI-EDU-01","S01","1","1000.00","7","F2")
        f.process()
        self.assertEqual(self.rows()[2]["numero"],"V-EDU-000002")
        with self.assertRaises(ValueError):f.rectify("erp",fid2,"R1","S","800.00")
        f.rectify("erp",fid2,"R5","S","800.00");f.process()
        rect2=self.rows()[3];d2=aeat.parse(rect2["xml"])
        self.assertEqual(rect2["estado"],"Aceptada")
        self.assertEqual((d2["Base"],d2["CuotaTotal"],d2["ImporteTotal"],d2["BaseRectificada"],d2["CuotaRectificada"]),("800.00","56.00","856.00","1000.00","70.00"))
        self.assertTrue(all(ok for _,ok in f.audit("EMP-EDU-0001","erp")))
    def test_operaciones(self):
        f.install_cert(self.p12,self.pw)
        fid=f.emit("erp","CLI-EDU-01","S01","1","1000.00","7","F1",sim_error=True)
        f.process();original=self.rows()[0]
        self.assertEqual(original["estado"],"Aceptada")
        self.assertEqual(self.client.get("/erp/corregir/"+str(fid)).status_code,200)
        r=self.post("/erp/corregir/"+str(fid),kind="Subsanacion",confirmar="on")
        self.assertIn("/detalle/",r.location)
        self.assertEqual(self.client.get(r.location).status_code,200)
        f.process()
        o,sub=self.rows()
        self.assertEqual(o["xml"],original["xml"])
        self.assertEqual(sub["estado"],"Aceptada")
        d=aeat.parse(sub["xml"])
        self.assertEqual(d["DescripcionOperacion"],"Servicios administrativos")
        self.assertEqual(d["NumSerieFactura"],o["numero"])
        self.assertEqual(d["Huella"],o["huella"])
        self.assertEqual(self.client.get("/erp/pdf/"+str(sub["id"])).status_code,404)
        args={k:v[0] for k,v in parse_qs(urlparse(documentos.cotejo_url(aeat.parse(o["xml"]))).query).items()}
        self.assertEqual(cotejo.lookup(**args),"found")
        with self.assertRaises(ValueError):f.operation("erp",fid,"Subsanacion")
        f.operation("erp",fid,"Anulacion")
        self.assertEqual(cotejo.lookup(**args),"found")
        f.process()
        self.assertEqual(self.rows()[2]["estado"],"Aceptada")
        self.assertEqual(cotejo.lookup(**args),"annulled")
        self.assertIn(b"Registro anulado",cotejo.app.test_client().get("/cotejo",query_string=args).data)
        with self.assertRaises(ValueError):f.rectify("erp",fid,"R1","I","800.00")
        with self.assertRaises(ValueError):f.operation("erp",fid,"Anulacion")
        f.emit("erp","CLI-EDU-01","S01","1","100.00","7","F1")
        f.process()
        self.assertEqual(self.rows()[3]["numero"],"V-EDU-000002")
        self.assertEqual(self.rows()[3]["estado"],"Aceptada")
        self.assertTrue(all(ok for _,ok in f.audit("EMP-EDU-0001","erp")))
    def test_multiline(self):
        f.install_cert(self.p12,self.pw)
        gestion.save_master(f,"clientes","CLI-EDU-03","Cliente de prueba EDU")
        gestion.save_master(f,"articulos","S04","Cuadernos","12.50","3")
        self.assertIn(b"Cuadernos",self.client.get("/erp/gestion/articulos").data)
        self.assertIn(b"Cliente de prueba EDU",self.client.get("/erp/gestion/clientes").data)
        self.assertEqual(self.client.get("/erp/borrador/nuevo").status_code,200)
        lines=[{"concepto":"Servicios","cantidad":"2","precio":"500.00","descuento":"10","tipo":"7"},{"concepto":"Cuadernos","cantidad":"4","precio":"12.50","descuento":"0","tipo":"3"}]
        did=gestion.save_draft(f,"erp","CLI-EDU-03","F1",lines)
        self.assertEqual(len(self.rows()),0)
        self.assertIn(b"1014.50",self.client.get("/erp/borrador/"+str(did)).data)
        # 900 + 63 + 50 + 1.50 = 1014.50
        r=self.post("/erp/borrador/"+str(did)+"/expedir",confirmar="on")
        self.assertIn("/detalle/",r.location)
        fid=self.rows()[0]["id"]
        self.assertEqual(gestion.issue(f,"erp",did),fid)
        self.assertEqual(len(self.rows()),1)
        with self.assertRaises(ValueError):gestion.save_draft(f,"erp","CLI-EDU-03","F1",lines,did)
        gestion.save_master(f,"clientes","CLI-EDU-03","Nombre cambiado EDU")
        d=aeat.parse(self.rows()[0]["xml"])
        self.assertEqual(d["ClienteEDU"],"Cliente de prueba EDU")
        self.assertEqual((d["Base"],d["CuotaTotal"],d["ImporteTotal"]),("950.00","64.50","1014.50"))
        self.assertIn(b"1014.50",self.client.get(r.location).data)
        self.assertTrue(self.client.get("/erp/pdf/"+str(fid)).data.startswith(b"%PDF-"))
        f.process();self.assertEqual(self.rows()[0]["estado"],"Aceptada")
        self.assertTrue(all(ok for _,ok in f.audit("EMP-EDU-0001","erp")))
        args={k:v[0] for k,v in parse_qs(urlparse(documentos.cotejo_url(d)).query).items()}
        self.assertEqual(cotejo.lookup(**args),"found")
        d["LineasEDU"]=d["LineasEDU"].replace("Cuadernos","Papel")
        with self.assertRaises(ValueError):aeat.validate(d)
        with self.assertRaises(ValueError):f.rectify("erp",fid,"R1","I","900.00")
    def test_incidencias(self):
        f.install_cert(self.p12,self.pw)
        e="EMP-EDU-0001";system=f.MODES["erp"][1]
        self.assertEqual(self.client.get("/erp/incidencias").status_code,200)
        fid=f.emit("erp","CLI-EDU-01","S01","1","1000.00","7","F1")
        original=self.rows()[0]["xml"]
        self.assertEqual(self.post("/erp/incidencias",action="arm",case="indisponible").status_code,302)
        f.process();self.assertEqual(self.rows()[0]["estado"],"Pendiente")
        self.assertIn("EDU-SERVICIO",self.rows()[0]["detalle"])
        incidencias.arm(f.DATA,e,system,"respuesta_perdida")
        f.process();self.assertEqual(self.rows()[0]["estado"],"Pendiente")
        args={k:v[0] for k,v in parse_qs(urlparse(documentos.cotejo_url(aeat.parse(original))).query).items()}
        self.assertEqual(cotejo.lookup(**args),"found")
        f.process();self.assertEqual(self.rows()[0]["estado"],"Aceptada")
        self.assertIn("EDU-DUP",self.rows()[0]["detalle"])
        self.assertEqual(self.rows()[0]["xml"],original)
        with f.tx() as c:
            attempts=c.execute("SELECT * FROM intentos_edu WHERE factura=? ORDER BY id",(fid,)).fetchall()
        self.assertEqual([a["http"] for a in attempts],[503,None,200])
        self.assertEqual(self.client.get("/erp/intentos/"+str(fid)).status_code,200)
        fid2=f.emit("erp","CLI-EDU-01","S01","1","100.00","7","F1")
        incidencias.arm(f.DATA,e,system,"advertencia")
        f.process();self.assertEqual(self.rows()[1]["estado"],"Aceptada")
        self.assertIn("EDU-AVISO",self.rows()[1]["detalle"])
        status,body=envio.send(self.rows()[1]["xml"],self.p12,self.pw,aeat.DATA/"aeat-server.pem")
        self.assertEqual(aeat.parse(body,"Respuesta")["EstadoRegistro"],"AceptadoConErrores")
        fid3=f.emit("erp","CLI-EDU-01","S01","1","200.00","7","F1")
        fid4=f.emit("erp","CLI-EDU-01","S01","1","300.00","7","F1")
        incidencias.arm(f.DATA,e,system,"rechazo");f.process()
        self.assertEqual([r["estado"] for r in self.rows()][2:],["Rechazada","Pendiente"])
        self.assertEqual(self.post("/erp/reintentar/"+str(fid3)).status_code,302)
        f.process();self.assertTrue(all(r["estado"]=="Aceptada" for r in self.rows()))
        fid5=f.emit("erp","CLI-EDU-01","S01","1","400.00","7","F1")
        incidencias.arm(f.DATA,e,system,"representacion");f.process()
        self.assertEqual(self.rows()[4]["estado"],"Pendiente")
        self.assertIn("EDU-SIM-REP",self.rows()[4]["detalle"])
        f.process();self.assertEqual(self.rows()[4]["estado"],"Aceptada")
        self.assertTrue(all(ok for _,ok in f.audit(e,"erp")))
        self.assertEqual(incidencias.status(f.DATA,e,system)[0],None)
        self.assertEqual(self.post("/erp/reintentar/"+str(fid5)).status_code,409)
    def test_noverifactu(self):
        f.install_cert(self.p12,self.pw)
        ca_client=lab.app.test_client()
        with patch.object(nv.cfg,"local_get",side_effect=lambda path:ca_client.get(path).data):
            self.assertEqual(self.client.get("/no-vf").status_code,200)
            self.assertEqual(self.post("/no-vf/expedir",client="CLI-EDU-01",base="1000.00",rate="7").status_code,302)
            self.assertEqual(self.post("/no-vf/expedir",client="CLI-EDU-02",base="200.00",rate="7").status_code,302)
            self.assertEqual(len(self.rows()),0)
            f.process()
            with aeat.db() as c:self.assertEqual(c.execute("SELECT COUNT(*) FROM registros").fetchone()[0],0)
            checks=nv.audit(f)
            self.assertEqual(len(checks),4)
            self.assertTrue(all(r["valida"] for r in checks))
            raw=self.client.get("/no-vf/xml/factura/1").data
            self.assertIn(b"SignatureValue",raw)
            self.assertIn(b"1070.00",raw)
            response=self.post("/no-vf/exportar")
            self.assertEqual(response.status_code,200)
            with zipfile.ZipFile(io.BytesIO(response.data)) as z:
                self.assertEqual(set(z.namelist()),{"LEEME.txt","ca.pem","crl.pem","informe.json","manifiesto.xml","factura/000001.xml","factura/000002.xml","evento/000001.xml","evento/000002.xml","evento/000003.xml","evento/000004.xml"})
                self.assertEqual(z.read("factura/000001.xml"),raw)
                self.assertNotIn(b"PRIVATE KEY",z.read("ca.pem"))
            ca,crl=nv.trust(f.DATA)
            self.assertTrue(insp.inspect_zip(response.data,ca,crl)["valida"])
            f.credential=None
            result=self.post("/inspeccion",zip=(io.BytesIO(response.data),"inspeccion.zip"))
            self.assertIn(b"superada",result.data)
            f.install_cert(self.p12,self.pw)
            for target,remove in [("factura/000002.xml",True),("factura/000001.xml",False)]:
                buf=io.BytesIO()
                with zipfile.ZipFile(io.BytesIO(response.data)) as src,zipfile.ZipFile(buf,"w") as dst:
                    for n in src.namelist():
                        if n==target and remove:continue
                        data=src.read(n)
                        if n==target:data=data.replace(b"1070.00",b"1071.00",1)
                        dst.writestr(n,data)
                result=insp.inspect_zip(buf.getvalue(),ca,crl)
                self.assertFalse(result["valida"])
                self.assertIn(target,result["faltantes"] if remove else result["alterados"])
            with nv.tx(f.DATA) as c:
                c.execute("UPDATE archivo SET xml=? WHERE clase='factura' AND seq=1",(raw.replace(b"1070.00",b"1071.00",1),))
            self.assertTrue(any(not r["integridad"] for r in nv.audit(f)))
            with nv.tx(f.DATA) as c:
                c.execute("DELETE FROM archivo WHERE clase='factura' AND seq=1")
            checks=nv.audit(f)
            self.assertTrue(any(not r["integridad"] for r in checks if r["clase"]=="factura"))
        f.credential=None
        self.assertEqual(self.client.get("/no-vf/xml/factura/1").status_code,403)
    def test_csrf(self):
        self.assertEqual(self.client.post("/erp/conexion").status_code,403)
if __name__=="__main__":unittest.main()
