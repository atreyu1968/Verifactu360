import os,tempfile,unittest,io,shutil,subprocess
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives.serialization import pkcs12
from asn1crypto import cms
import app as lab
import configurador as cfg
import firma360 as firma
import firma_avanzada as av
from io import BytesIO
from reportlab.pdfgen import canvas
from lxml import etree
from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
from pyhanko.pdf_utils.generic import pdf_name, pdf_string

class Firma(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.old=lab.DATA
        self.oldpw=os.environ.get("EDU_CA_PASSWORD")
        lab.DATA=Path(self.temp.name)
        os.environ["EDU_CA_PASSWORD"]="solo-laboratorio-123"
        lab.init();lab.ca()
        self.client=lab.app.test_client();self.client.get("/")
        with self.client.session_transaction() as s:self.csrf=s["csrf"]
        self.folder=lab.DATA/"cliente";self.folder.mkdir()
        csr=cfg.request_files(self.folder,"clave-laboratorio-123").read_bytes()
        self.assertEqual(self.post("/solicitud",empresa="EMP-EDU-0001",tipo="representante",csr=(io.BytesIO(csr),"solicitud.pem")).status_code,302)
        self.sid=lab.listrows("solicitudes")[0]["id"]
        self.assertEqual(self.post("/acreditar/"+self.sid,confirmar="on").status_code,302)
        self.assertEqual(self.post("/emitir/"+self.sid).status_code,302)
        self.ca=self.client.get("/ca.pem").data;self.crl=self.client.get("/crl.pem").data
        self.cert=self.client.get("/certificado/"+self.sid).data
        self.pw=b"copia-laboratorio-123"
        self.p12=cfg.package_bytes(self.folder,"clave-laboratorio-123",self.pw.decode(),self.cert,self.ca,self.crl)
        self.document=b"<documento>SIMULACION EDU: importe 1070.00 EUR</documento>\r\n"
    def tearDown(self):
        lab.DATA=self.old
        if self.oldpw is None:os.environ.pop("EDU_CA_PASSWORD",None)
        else:os.environ["EDU_CA_PASSWORD"]=self.oldpw
        self.temp.cleanup()
    def post(self,url,**data):return self.client.post(url,data={"csrf":self.csrf,**data})
    def sign(self):return firma.sign_document(self.document,self.p12,self.pw,self.ca,self.crl)
    def test_integrity(self):
        sig=self.sign()
        r=firma.verify_document(self.document,sig,self.ca,self.crl)
        self.assertTrue(r["valida"]);self.assertTrue(r["integridad"]);self.assertTrue(r["confianza"])
        r=firma.verify_document(self.document.replace(b"1070",b"1071"),sig,self.ca,self.crl)
        self.assertFalse(r["valida"]);self.assertFalse(r["integridad"]);self.assertTrue(r["confianza"])
        r=firma.verify_document(self.document,sig,self.ca,b"CRL invalida")
        self.assertTrue(r["integridad"]);self.assertFalse(r["valida"]);self.assertFalse(r["confianza"])
        envelope=cms.ContentInfo.load(sig)
        signer=envelope["content"]["signer_infos"][0]
        raw=signer["signature"].native
        signer["signature"]=bytes([raw[0]^1])+raw[1:]
        self.assertFalse(firma.verify_document(self.document,envelope.dump(),self.ca,self.crl)["integridad"])
        with self.assertRaises(ValueError):firma.verify_document(self.document,sig+b"extra",self.ca,self.crl)
        with self.assertRaises(ValueError):firma.sign_document(self.document,self.p12,b"incorrecta",self.ca,self.crl)
    def test_revocation(self):
        sig=self.sign()
        self.assertEqual(self.post("/revocar/"+self.sid).status_code,302)
        crl=self.client.get("/crl.pem").data
        r=firma.verify_document(self.document,sig,self.ca,crl)
        self.assertTrue(r["integridad"]);self.assertEqual(r["estado"],"Revocado");self.assertFalse(r["valida"])
        with self.assertRaises(ValueError):firma.sign_document(self.document,self.p12,self.pw,self.ca,crl)
    def test_pdf_incrustado(self):
        buffer=BytesIO();c=canvas.Canvas(buffer,pageCompression=0);c.drawString(40,700,"EDU importe 1070.00");c.save()
        original=buffer.getvalue()
        signed=av.sign_pdf(original,self.p12,self.pw,self.ca,self.crl)
        self.assertNotEqual(original,signed)
        self.assertTrue(av.verify_pdf(signed,self.ca,self.crl)["valida"])
        changed=signed.replace(b"1070.00",b"1071.00",1)
        self.assertNotEqual(changed,signed)
        self.assertFalse(av.verify_pdf(changed,self.ca,self.crl)["valida"])
        writer=IncrementalPdfFileWriter(BytesIO(signed));writer.root[pdf_name("/EduCambio")]=pdf_string("Cambio posterior");writer.update_root()
        out=BytesIO();writer.write(out)
        self.assertFalse(av.verify_pdf(out.getvalue(),self.ca,self.crl)["valida"])
        self.assertEqual(self.post("/revocar/"+self.sid,confirmar="on").status_code,302)
        self.assertFalse(av.verify_pdf(signed,self.ca,self.client.get("/crl.pem").data)["valida"])
    def test_xml_incrustado(self):
        signed=av.sign_xml(self.document,self.p12,self.pw,self.ca,self.crl)
        self.assertTrue(av.verify_xml(signed,self.ca,self.crl)["valida"])
        changed=signed.replace(b"1070.00",b"1071.00",1)
        with self.assertRaises(Exception):av.verify_xml(changed,self.ca,self.crl)
        root=etree.fromstring(signed);root.insert(0,etree.Element("nuevo"))
        with self.assertRaises(Exception):av.verify_xml(etree.tostring(root),self.ca,self.crl)
        with self.assertRaises(ValueError):av.sign_xml(b'<!DOCTYPE x [<!ENTITY a "EDU">]><x>&a;</x>',self.p12,self.pw,self.ca,self.crl)
        self.assertEqual(self.post("/revocar/"+self.sid).status_code,302)
        self.assertFalse(av.verify_xml(signed,self.ca,self.client.get("/crl.pem").data)["valida"])
    @unittest.skipUnless(shutil.which("openssl"),"OpenSSL CLI no instalado")
    def test_openssl(self):
        sig=self.sign()
        (self.folder/"doc.xml").write_bytes(self.document)
        (self.folder/"doc.p7s").write_bytes(sig)
        (self.folder/"ca.pem").write_bytes(self.ca)
        r=subprocess.run(["openssl","cms","-verify","-binary","-inform","DER","-in","doc.p7s","-content","doc.xml","-CAfile","ca.pem","-purpose","any","-out","verified.xml"],cwd=self.folder,capture_output=True,timeout=15)
        self.assertEqual(r.returncode,0,r.stderr.decode())
        self.assertEqual((self.folder/"verified.xml").read_bytes(),self.document)
if __name__=="__main__":unittest.main()
