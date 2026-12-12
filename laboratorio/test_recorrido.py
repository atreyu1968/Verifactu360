"""Prueba de aceptación del participante: procesos reales, no cliente Flask simulado."""
import io, re, tempfile, unittest, sqlite3, zipfile
from pathlib import Path
from contextlib import closing
from urllib.parse import urlparse
import requests
import arranque
import configurador as cfg
import firma_avanzada as av
import documentos
import aeat360 as aeat

class Recorrido(unittest.TestCase):
    def test_participante(self):
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp)/"datos";client=Path(tmp)/"cliente";client.mkdir()
            supervisor=arranque.Supervisor(data)
            password="CA-educativa-pruebas-123"
            auth=requests.Session();billing=requests.Session()
            for session in (auth,billing):session.trust_env=False
            self.addCleanup(auth.close);self.addCleanup(billing.close)
            base="http://127.0.0.1:8765";erp="http://127.0.0.1:8767"
            def get(session,url):
                r=session.get(url,timeout=20);r.raise_for_status();return r
            def post(session,url,referer,fields=None,files=None):
                page=get(session,referer).text
                token=re.search(r'name="csrf" value="([^"]+)"',page)
                self.assertIsNotNone(token,referer)
                r=session.post(url,data={"csrf":token[1],**(fields or {})},files=files,timeout=40)
                r.raise_for_status();return r
            try:
                supervisor.start(password);self.assertTrue(supervisor.running())
                # Certificación mediante el flujo web y el configurador local.
                csr=cfg.request_files(client,"clave-educativa-123").read_bytes()
                r=post(auth,base+"/solicitud",base+"/solicitud",{"empresa":"EMP-EDU-0001","tipo":"representante"},{"csr":("solicitud.pem",csr)})
                sid=re.search(r"SOL-EDU-[A-F0-9]{12}",r.text)[0]
                post(auth,base+"/acreditar/"+sid,base+"/acreditacion",{"confirmar":"on"})
                post(auth,base+"/emitir/"+sid,base+"/certificados")
                ca=cfg.local_get("/ca.pem");crl=cfg.local_get("/crl.pem")
                cert=cfg.local_get("/certificado/"+sid)
                p12pw="copia-educativa-456"
                p12=cfg.package_bytes(client,"clave-educativa-123",p12pw,cert,ca,crl)
                r=post(billing,erp+"/erp/certificado",erp+"/erp/certificado",{"password":p12pw},{"p12":("edu.p12",p12)})
                self.assertIn("Certificado educativo verificado",r.text)
                # Factura con IGIC, PDF y remisión real por TLS.
                r=post(billing,erp+"/erp/nueva",erp+"/erp/nueva",{"client":"CLI-EDU-01","product":"S01","qty":"1","price":"1000.00","rate":"7","kind":"F1"})
                self.assertIn("/detalle/",r.url)
                fid=r.url.rsplit("/",1)[1]
                raw=get(billing,erp+"/erp/xml/"+fid).content
                d=aeat.parse(raw)
                self.assertEqual(d["ImporteTotal"],"1070.00")
                pdf=get(billing,erp+"/erp/pdf/"+fid).content
                self.assertTrue(pdf.startswith(b"%PDF-"))
                post(billing,erp+"/erp/procesar",erp+"/erp/envios")
                result=get(billing,documentos.cotejo_url(d))
                self.assertIn("Factura localizada",result.text)
                signed=av.sign_pdf(pdf,p12,p12pw.encode(),ca,crl)
                self.assertTrue(av.verify_pdf(signed,ca,crl)["valida"])
                # Rectificativa, inspección NO VERI*FACTU y reinicio.
                r=post(billing,erp+"/erp/rectificar/"+fid,erp+"/erp/rectificar/"+fid,{"kind":"R1","method":"I","newbase":"800.00"})
                self.assertIn("/detalle/",r.url)
                rect=aeat.parse(get(billing,erp+"/erp/xml/"+r.url.rsplit("/",1)[1]).content)
                self.assertEqual(rect["ImporteTotal"],"-214.00")
                post(billing,erp+"/erp/procesar",erp+"/erp/envios")
                self.assertIn("Factura localizada",get(billing,documentos.cotejo_url(rect)).text)
                post(billing,erp+"/no-vf/expedir",erp+"/no-vf",{"client":"CLI-EDU-01","base":"1000.00","rate":"7"})
                z=post(billing,erp+"/no-vf/exportar",erp+"/no-vf").content
                with zipfile.ZipFile(io.BytesIO(z)) as archive:
                    self.assertIn("manifiesto.xml",archive.namelist());self.assertIn("factura/000001.xml",archive.namelist())
                r=post(billing,erp+"/inspeccion",erp+"/inspeccion",files={"zip":("inspeccion.zip",z)})
                self.assertIn("Comprobación superada",r.text)
                with closing(sqlite3.connect(data/"aeat.sqlite")) as c:
                    self.assertEqual(c.execute("SELECT COUNT(*) FROM registros").fetchone()[0],2)
                supervisor.stop();self.assertFalse(supervisor.running())
                supervisor.start(password)
                self.assertIn("Factura localizada",get(billing,documentos.cotejo_url(d)).text)
                self.assertEqual(cfg.local_get("/ca.pem"),ca)
                # El certificado de facturación no persiste en memoria tras reiniciar.
                billing.cookies.clear()
                r=post(billing,erp+"/erp/certificado",erp+"/erp/certificado",{"password":p12pw},{"p12":("edu.p12",p12)})
                self.assertIn("Certificado educativo verificado",r.text)
                self.assertIn("V-EDU-000001",get(billing,erp+"/erp/facturas").text)
            finally:
                supervisor.stop();auth.close();billing.close()
if __name__=="__main__":unittest.main()
