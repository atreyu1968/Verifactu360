"""Prueba de aceptación del participante: procesos reales, no cliente Flask simulado."""
import io, re, tempfile, unittest, sqlite3, zipfile, os, json
from cryptography import x509
from cryptography.hazmat.primitives import hashes
import firma360 as firma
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
            auth=requests.Session();billing=auth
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
            evidence=Path(os.environ["EDU_EVIDENCIAS"]).resolve() if os.environ.get("EDU_EVIDENCIAS") else None
            def save(unit,name,content):
                if evidence:
                    target=evidence/unit/name;target.parent.mkdir(parents=True,exist_ok=True)
                    target.write_bytes(content.encode("utf-8") if isinstance(content,str) else content)
            def process():
                post(billing,erp+"/erp/procesar",erp+"/erp/envios")
            def emit(price,mode="erp",error=False):
                fields={"client":"CLI-EDU-01","product":"S01","qty":"1","price":price,"rate":"7","kind":"F1"}
                if error:fields["sim_error"]="1"
                r=post(billing,erp+"/"+mode+"/nueva",erp+"/"+mode+"/nueva",fields)
                self.assertIn("/detalle/",r.url)
                ident=r.url.rsplit("/",1)[1]
                raw=get(billing,erp+"/"+mode+"/xml/"+ident).content
                return ident,raw,aeat.parse(raw)
            try:
                supervisor.start(password);self.assertTrue(supervisor.running())
                for url in (base,erp+"/erp",erp+"/libre",erp+"/no-vf","http://127.0.0.1:8768/cotejo"):
                    get(auth,url)
                save("UD01","arranque.txt","Cuatro procesos activos y páginas HTTP accesibles. Evidencia automatizada; no captura del lanzador.")
                # Abrir formularios de dos sedes en pestañas de un mismo navegador.
                cert_page=get(auth,base+"/solicitud")
                token_cert=re.search(r'name="csrf" value="([^"]+)"',cert_page.text)[1]
                billing_page=get(billing,erp+"/erp/certificado")
                token_bill=re.search(r'name="csrf" value="([^"]+)"',billing_page.text)[1]
                self.assertEqual(re.search(r'name="csrf" value="([^"]+)"',get(auth,base+"/solicitud").text)[1],token_cert)
                self.assertEqual(re.search(r'name="csrf" value="([^"]+)"',get(billing,erp+"/erp/certificado").text)[1],token_bill)
                self.assertNotEqual(token_cert,token_bill)
                # Certificación mediante el flujo web y el configurador local.
                previous_data=cfg.DATA;cfg.DATA=data
                try:opener,settings=cfg.prepare_request()
                finally:cfg.DATA=previous_data
                sid=cfg.submit_request(opener,settings,client,"clave-educativa-123","EMP-EDU-0001","representante")
                self.assertEqual((client/"expediente.txt").read_text().strip(),sid)
                self.assertIn(b"ENCRYPTED PRIVATE KEY",(client/"clave-edu.pem").read_bytes())
                with closing(sqlite3.connect(data/"laboratorio.sqlite")) as c:
                    public_request=c.execute("SELECT csr FROM solicitudes WHERE id=?",(sid,)).fetchone()[0]
                    self.assertIn(b"CERTIFICATE REQUEST",public_request)
                    self.assertNotIn(b"PRIVATE KEY",public_request)
                post(auth,base+"/acreditar/"+sid,base+"/acreditacion",{"confirmar":"on"})
                post(auth,base+"/emitir/"+sid,base+"/certificados")
                ca=cfg.local_get("/ca.pem");crl=cfg.local_get("/crl.pem")
                cert=cfg.local_get("/certificado/"+sid)
                p12pw="copia-educativa-456"
                p12=cfg.package_bytes(client,"clave-educativa-123",p12pw,cert,ca,crl)
                r=post(billing,erp+"/erp/certificado",erp+"/erp/certificado",{"password":p12pw},{"p12":("edu.p12",p12)})
                self.assertIn("Certificado educativo verificado",r.text)
                public=x509.load_pem_x509_certificate(cert)
                save("UD02","certificado-publico.json",json.dumps({"expediente":sid,"titular":public.subject.rfc4514_string(),"emisor":public.issuer.rfc4514_string(),"huella":public.fingerprint(hashes.SHA256()).hex().upper(),"vence":public.not_valid_after_utc.isoformat(),"estado":cfg.inspect_cert(cert,ca,crl)[2],"importacion":"Certificado educativo verificado"},ensure_ascii=False,indent=2))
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
                save("UD03","Ordinaria.pdf",pdf);save("UD03","Ordinaria.xml",raw)
                gid,graw,gd=emit("250.00","libre")
                self.assertEqual(gd["ImporteTotal"],"267.50");process()
                fields={"client":"CLI-EDU-01","kind":"F1","concepto":["Servicios administrativos","Cuadernos EDU"]+[""]*8,"cantidad":["2","4"]+["1"]*8,"precio":["500.00","12.50"]+["0.00"]*8,"descuento":["10","0"]+["0"]*8,"tipo":["7","3"]+["7"]*8}
                draft=post(billing,erp+"/erp/borrador/nuevo",erp+"/erp/borrador/nuevo",fields)
                self.assertIn("1014.50",draft.text);did=draft.url.rsplit("/",1)[1]
                multi=post(billing,erp+"/erp/borrador/"+did+"/expedir",draft.url,{"confirmar":"on"})
                self.assertIn("/detalle/",multi.url);mid=multi.url.rsplit("/",1)[1]
                mraw=get(billing,erp+"/erp/xml/"+mid).content;md=aeat.parse(mraw)
                self.assertEqual((md["Base"],md["CuotaTotal"],md["ImporteTotal"]),("950.00","64.50","1014.50"))
                self.assertEqual(md["Huella"],d["HuellaRegistro"]);process()
                save("UD03","Multilinea.xml",mraw);save("UD03","Multilinea.pdf",get(billing,erp+"/erp/pdf/"+mid).content)
                save("UD03","Gratuita.xml",graw)
                # UD04: desconexión y pérdida de respuesta con recuperación idempotente.
                post(billing,erp+"/erp/conexion",erp+"/erp/envios")
                iid,iraw,ird=emit("500.00");self.assertEqual(ird["ImporteTotal"],"535.00")
                post(billing,erp+"/erp/incidencias",erp+"/erp/incidencias",{"action":"arm","case":"respuesta_perdida"})
                post(billing,erp+"/erp/conexion",erp+"/erp/envios");process();process()
                self.assertIn("Factura localizada",get(billing,documentos.cotejo_url(ird)).text)
                history=get(billing,erp+"/erp/intentos/"+iid).text
                self.assertIn("Sin respuesta",history);self.assertIn("EDU-DUP",history)
                self.assertEqual(get(billing,erp+"/erp/xml/"+iid).content,iraw)
                response=get(billing,erp+"/erp/respuesta/"+iid).content
                self.assertEqual(aeat.parse(response,"Respuesta")["CodigoEDU"],"EDU-DUP")
                save("UD04","Registro.xml",iraw);save("UD04","Respuesta.xml",response)
                save("UD04","Historial.html",history);save("UD04","Cotejo.html",get(billing,documentos.cotejo_url(ird)).text)
                # Rectificativa, inspección NO VERI*FACTU y reinicio.
                r=post(billing,erp+"/erp/rectificar/"+fid,erp+"/erp/rectificar/"+fid,{"kind":"R1","method":"I","newbase":"800.00"})
                self.assertIn("/detalle/",r.url)
                rid=r.url.rsplit("/",1)[1];rraw=get(billing,erp+"/erp/xml/"+rid).content;rect=aeat.parse(rraw)
                self.assertEqual(rect["ImporteTotal"],"-214.00")
                post(billing,erp+"/erp/procesar",erp+"/erp/envios")
                self.assertIn("Factura localizada",get(billing,documentos.cotejo_url(rect)).text)
                rpdf=get(billing,erp+"/erp/pdf/"+rid).content
                save("UD05","Rectificativa.pdf",rpdf);save("UD05","Rectificativa.xml",rraw)
                aid,araw,ad=emit("100.00");process()
                a=post(billing,erp+"/erp/corregir/"+aid,erp+"/erp/corregir/"+aid,{"kind":"Anulacion","confirmar":"on"})
                self.assertIn("/detalle/",a.url);process()
                self.assertIn("Registro anulado",get(billing,documentos.cotejo_url(ad)).text)
                save("UD05","Anulacion.xml",get(billing,erp+"/erp/xml/"+a.url.rsplit("/",1)[1]).content)
                sid2,sraw,sd=emit("200.00",error=True);process()
                sub=post(billing,erp+"/erp/corregir/"+sid2,erp+"/erp/corregir/"+sid2,{"kind":"Subsanacion","confirmar":"on"})
                self.assertIn("/detalle/",sub.url);process()
                subraw=get(billing,erp+"/erp/xml/"+sub.url.rsplit("/",1)[1]).content
                self.assertEqual(aeat.parse(subraw)["DescripcionOperacion"],"Servicios administrativos")
                save("UD05","Subsanacion.xml",subraw)
                self.assertIn("Factura localizada",get(billing,documentos.cotejo_url(sd)).text)
                signed=av.sign_pdf(rpdf,p12,p12pw.encode(),ca,crl)
                self.assertTrue(av.verify_pdf(signed,ca,crl)["valida"])
                save("UD05","Firmado.pdf",signed)
                # Una copia alterada de PDF: añadir revisión incremental sin volver a firmar.
                from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
                from pyhanko.pdf_utils import generic
                w=IncrementalPdfFileWriter(io.BytesIO(signed));w.root[generic.pdf_name("/Lang")]=generic.pdf_string("es-ES");w.update_root()
                changed=io.BytesIO();w.write(changed)
                verification=av.verify_pdf(changed.getvalue(),ca,crl)
                self.assertFalse(verification["valida"])
                save("UD05","verificacion.txt","Original: válida. Copia con revisión incremental: no válida.")
                with closing(sqlite3.connect(data/"aeat.sqlite")) as c:
                    received=c.execute("SELECT COUNT(*) FROM registros").fetchone()[0]
                    self.assertEqual(received,9)
                post(billing,erp+"/no-vf/expedir",erp+"/no-vf",{"client":"CLI-EDU-01","base":"1000.00","rate":"7"})
                audit=post(billing,erp+"/no-vf/auditar",erp+"/no-vf");self.assertIn("Válido",audit.text)
                z=post(billing,erp+"/no-vf/exportar",erp+"/no-vf").content
                with zipfile.ZipFile(io.BytesIO(z)) as archive:
                    self.assertIn("manifiesto.xml",archive.namelist());self.assertIn("factura/000001.xml",archive.namelist())
                r=post(billing,erp+"/inspeccion",erp+"/inspeccion",files={"zip":("inspeccion.zip",z)})
                self.assertIn("Comprobación superada",r.text)
                save("UD06","Expediente_original.zip",z);save("UD06","Integro.html",r.text)
                changed=io.BytesIO()
                with zipfile.ZipFile(io.BytesIO(z)) as src,zipfile.ZipFile(changed,"w",zipfile.ZIP_DEFLATED) as dst:
                    for n in src.namelist():
                        if n!="factura/000001.xml":dst.writestr(n,src.read(n))
                r=post(billing,erp+"/inspeccion",erp+"/inspeccion",files={"zip":("prueba.zip",changed.getvalue())})
                self.assertIn("Incidencias detectadas",r.text);self.assertIn("factura/000001.xml",r.text)
                save("UD06","Incidencia.html",r.text)
                with closing(sqlite3.connect(data/"aeat.sqlite")) as c:
                    self.assertEqual(c.execute("SELECT COUNT(*) FROM registros").fetchone()[0],received)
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
