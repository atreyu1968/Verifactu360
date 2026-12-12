"""Herramienta local. Nunca transmite la clave privada."""
import argparse, getpass, os
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID

def password(prompt):
    p=getpass.getpass(prompt)
    if len(p)<12: raise SystemExit("Use al menos 12 caracteres de laboratorio.")
    if p!=getpass.getpass("Repita la contraseña: "): raise SystemExit("Las contraseñas no coinciden.")
    return p.encode()
def write_new(path,data):
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as f: f.write(data)
def request_cert():
    if Path("clave-edu.pem").exists() or Path("solicitud.pem").exists(): raise SystemExit("Ya existen archivos. Utilice un directorio de práctica nuevo.")
    p=password("Contraseña de la clave local: ")
    k=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    csr=x509.CertificateSigningRequestBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"SOLICITUD EDU")])).sign(k,hashes.SHA256())
    write_new("clave-edu.pem",k.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(p)))
    write_new("solicitud.pem",csr.public_bytes(serialization.Encoding.PEM))
    print("Adjunte solicitud.pem en Certifica360. NO comparta clave-edu.pem.")
def package(cert_path,ca_path):
    k=serialization.load_pem_private_key(Path("clave-edu.pem").read_bytes(),password=getpass.getpass("Contraseña de la clave local: ").encode())
    cert=x509.load_pem_x509_certificate(Path(cert_path).read_bytes())
    ca=x509.load_pem_x509_certificate(Path(ca_path).read_bytes())
    if not any("Certifica360 EDU" in a.value for a in ca.subject.get_attributes_for_oid(NameOID.COMMON_NAME)): raise SystemExit("CA no identificada como educativa.")
    cert.verify_directly_issued_by(ca)
    if k.public_key().public_numbers()!=cert.public_key().public_numbers(): raise SystemExit("El certificado no corresponde a esta clave.")
    p=password("Contraseña del archivo P12: ")
    write_new("certificado-edu.p12",pkcs12.serialize_key_and_certificates(b"Certifica360 EDU - solo laboratorio",k,cert,[ca],serialization.BestAvailableEncryption(p)))
    print("Creado certificado-edu.p12. No instalar en el almacén global de confianza.")
if __name__=="__main__":
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("solicitud")
    p=sub.add_parser("empaquetar");p.add_argument("cert");p.add_argument("ca")
    a=parser.parse_args()
    if a.command=="solicitud": request_cert()
    else: package(a.cert,a.ca)
