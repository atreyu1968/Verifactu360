import os, tempfile, threading, unittest
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID
import app as lab
import aeat360 as aeat
import envio

class Receiver(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.old=(lab.DATA,aeat.DATA,os.environ.get("EDU_CA_PASSWORD"))
        lab.DATA=aeat.DATA=Path(self.temp.name)
        os.environ["EDU_CA_PASSWORD"]="educativo-solo-pruebas-123"
        lab.init()
        _,ca=lab.ca()
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        csr=x509.CertificateSigningRequestBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"SOLICITUD EDU")])).sign(key,hashes.SHA256()).public_bytes(serialization.Encoding.PEM)
        with lab.tx() as c:
            c.execute("INSERT INTO solicitudes(id,empresa,tipo,csr,estado,creado) VALUES (?,?,?,?,?,?)",("SOL-EDU-TEST","EMP-EDU-0001","representante",csr,"Acreditado",lab.now().isoformat()))
            cert=lab.issue(c,lab.getrow(c,"SOL-EDU-TEST"))
        self.pw=b"password-edu"
        self.p12=pkcs12.serialize_key_and_certificates(b"EDU",key,cert,[ca],serialization.BestAvailableEncryption(self.pw))
        self.s=aeat.server(port=0)
        self.thread=threading.Thread(target=self.s.serve_forever,daemon=True);self.thread.start()
    def tearDown(self):
        self.s.shutdown();self.s.server_close();self.thread.join()
        lab.DATA,aeat.DATA,old=self.old
        if old is None: os.environ.pop("EDU_CA_PASSWORD",None)
        else:os.environ["EDU_CA_PASSWORD"]=old
        self.temp.cleanup()
    def send(self,raw,path="/soap/edu"):
        return envio.send(raw,self.p12,self.pw,aeat.DATA/"aeat-server.pem",port=self.s.server_port,path=path)
    def prepare(self,n,prev="",empresa="EMP-EDU-0001"):
        return envio.prepare(empresa,n,"SIF-EDU-1","1000.00","7","IGIC",prev)
    def test_remision(self):
        raw=self.prepare("EDU-0001")
        status,body=self.send(raw)
        self.assertEqual(status,200);self.assertEqual(aeat.parse(body,"Respuesta")["CodigoEDU"],"EDU-OK")
        self.assertEqual(aeat.parse(self.send(raw)[1],"Respuesta")["CodigoEDU"],"EDU-DUP")
        d=aeat.parse(raw);d["ImporteTotal"]="1071.00"
        self.assertEqual(aeat.parse(self.send(aeat.envelope("RegistroAlta",d))[1],"Respuesta")["EstadoRegistro"],"Incorrecto")
        self.assertEqual(aeat.parse(self.send(self.prepare("EDU-0002"))[1],"Respuesta")["CodigoEDU"],"EDU-CADENA")
        self.assertEqual(aeat.parse(self.send(self.prepare("EDU-0002",aeat.parse(raw)["HuellaRegistro"]))[1],"Respuesta")["CodigoEDU"],"EDU-OK")
        self.assertEqual(aeat.parse(self.send(self.prepare("EDU-0003",empresa="EMP-EDU-9999"))[1],"Respuesta")["CodigoEDU"],"EDU-REP")
        self.assertIn(b"EDU-0002",self.send(b"",path="/registros")[1])
        with lab.tx() as c:c.execute("UPDATE solicitudes SET estado='Revocado',revocado=? WHERE id=?",(lab.now().isoformat(),"SOL-EDU-TEST"))
        self.assertEqual(self.send(raw)[0],403)
if __name__=="__main__":unittest.main()
