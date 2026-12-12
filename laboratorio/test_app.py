import io, os, tempfile, unittest
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives.serialization import pkcs12
import app as lab
import configurador as cfg

class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.previous=lab.DATA
        self.old_password=os.environ.get("EDU_CA_PASSWORD")
        lab.DATA=Path(self.temp.name)
        os.environ["EDU_CA_PASSWORD"]="educativo-solo-pruebas-123"
        lab.init()
        lab.ca()
        lab.app.config["TESTING"]=True
        self.client=lab.app.test_client()
        self.client.get("/")
        with self.client.session_transaction() as s: self.csrf=s["csrf"]
    def tearDown(self):
        lab.DATA=self.previous
        if self.old_password is None: os.environ.pop("EDU_CA_PASSWORD",None)
        else: os.environ["EDU_CA_PASSWORD"]=self.old_password
        self.temp.cleanup()
    def post(self,url,**data): return self.client.post(url,data={"csrf":self.csrf,**data})
    def test_lifecycle(self):
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        csr=x509.CertificateSigningRequestBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"SOLICITUD EDU")])).sign(key,hashes.SHA256()).public_bytes(serialization.Encoding.PEM)
        self.assertEqual(self.post("/solicitud",empresa="EMP-EDU-0001",tipo="representante",csr=(io.BytesIO(csr),"solicitud.pem")).status_code,302)
        sid=lab.listrows("solicitudes")[0]["id"]
        self.assertEqual(self.post("/emitir/"+sid).status_code,409)
        self.assertEqual(self.post("/acreditar/"+sid,confirmar="on").status_code,302)
        self.assertEqual(self.post("/emitir/"+sid).status_code,302)
        self.assertEqual(self.post("/emitir/"+sid).status_code,409)
        cert=x509.load_pem_x509_certificate(self.client.get("/certificado/"+sid).data)
        ca=x509.load_pem_x509_certificate(self.client.get("/ca.pem").data)
        cert.verify_directly_issued_by(ca)
        self.assertEqual(cert.public_key().public_numbers(),key.public_key().public_numbers())
        data=pkcs12.serialize_key_and_certificates(b"EDU",key,cert,[ca],serialization.BestAvailableEncryption(b"password-edu"))
        k,c,chain=pkcs12.load_key_and_certificates(data,b"password-edu")
        self.assertEqual(c.serial_number,cert.serial_number)
        self.assertEqual(k.public_key().public_numbers(),key.public_key().public_numbers())
        self.assertEqual(len(chain),1)
        self.assertIn(b"Vigente",self.client.get("/estado/"+sid).data)
        self.assertEqual(self.post("/revocar/"+sid).status_code,302)
        self.assertIn(b"Revocado",self.client.get("/estado/"+sid).data)
        crl=x509.load_pem_x509_crl(self.client.get("/crl.pem").data)
        self.assertTrue(crl.is_signature_valid(ca.public_key()))
        self.assertIsNotNone(crl.get_revoked_certificate_by_serial_number(cert.serial_number))
    def test_configurador_renovacion(self):
        folder=Path(self.temp.name)/"cliente";folder.mkdir()
        pw="clave-educativa-123";p12pw="copia-educativa-456"
        csr=cfg.request_files(folder,pw).read_bytes()
        self.assertIn(b"ENCRYPTED PRIVATE KEY",(folder/"clave-edu.pem").read_bytes())
        with self.assertRaises(ValueError):cfg.request_files(folder,pw)
        self.assertEqual(self.post("/solicitud",empresa="EMP-EDU-0001",tipo="representante",csr=(io.BytesIO(csr),"solicitud.pem")).status_code,302)
        sid=lab.listrows("solicitudes")[0]["id"]
        self.assertEqual(self.post("/acreditar/"+sid,confirmar="on").status_code,302)
        self.assertEqual(self.post("/emitir/"+sid).status_code,302)
        raw=self.client.get("/certificado/"+sid).data;ca=self.client.get("/ca.pem").data;crl=self.client.get("/crl.pem").data
        self.assertEqual(cfg.inspect_cert(raw,ca,crl)[2],"Vigente")
        p12=cfg.package_bytes(folder,pw,p12pw,raw,ca,crl)
        k,c,chain=pkcs12.load_key_and_certificates(p12,p12pw.encode())
        self.assertEqual(c.public_key().public_numbers(),k.public_key().public_numbers())
        with self.assertRaises(ValueError):cfg.package_bytes(folder,"incorrecta-123",p12pw,raw,ca,crl)
        self.assertIn(b"Solicitar renov",self.client.get("/solicitud?renueva="+sid).data)
        self.assertEqual(self.post("/solicitud",empresa="EMP-EDU-0001",tipo="representante",renueva=sid,csr=(io.BytesIO(csr),"solicitud.pem")).status_code,400)
        folder2=Path(self.temp.name)/"renovacion";folder2.mkdir()
        csr2=cfg.request_files(folder2,pw).read_bytes()
        with self.assertRaises(ValueError):cfg.package_bytes(folder2,pw,p12pw,raw,ca,crl)
        self.assertEqual(self.post("/solicitud",empresa="EMP-EDU-0001",tipo="representante",renueva=sid,csr=(io.BytesIO(csr2),"solicitud.pem")).status_code,302)
        renewed=lab.listrows("solicitudes")[0]
        self.assertEqual(renewed["renueva"],sid)
        self.assertEqual(self.post("/acreditar/"+renewed["id"],confirmar="on").status_code,302)
        self.assertEqual(self.post("/emitir/"+renewed["id"]).status_code,302)
        new_raw=self.client.get("/certificado/"+renewed["id"]).data
        self.assertNotEqual(x509.load_pem_x509_certificate(new_raw).serial_number,c.serial_number)
        self.assertEqual(self.post("/revocar/"+sid).status_code,302)
        crl=self.client.get("/crl.pem").data
        self.assertEqual(cfg.inspect_cert(raw,ca,crl)[2],"Revocado")
        self.assertEqual(cfg.inspect_cert(new_raw,ca,crl)[2],"Vigente")
        with self.assertRaises(ValueError):cfg.package_bytes(folder,pw,p12pw,raw,ca,crl)
        self.assertTrue(cfg.package_bytes(folder2,pw,p12pw,new_raw,ca,crl))
        self.assertEqual(self.post("/solicitud",empresa="EMP-EDU-0001",tipo="representante",csr=(io.BytesIO(csr+b"PRIVATE KEY"),"solicitud.pem")).status_code,400)
    def test_csrf(self):
        self.assertEqual(self.client.post("/empresas",data={"nombre":"Empresa EDU","territorio":"Canarias"}).status_code,403)
    def test_foreign_csr(self):
        k=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        csr=x509.CertificateSigningRequestBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"NO EDU")])).sign(k,hashes.SHA256()).public_bytes(serialization.Encoding.PEM)
        self.assertEqual(self.post("/solicitud",empresa="EMP-EDU-0001",tipo="persona",csr=(io.BytesIO(csr),"solicitud.pem")).status_code,400)

if __name__=="__main__": unittest.main()
