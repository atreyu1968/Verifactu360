"""Firmas educativas incrustadas. Sin TSA, confianza pública ni validación histórica."""
from io import BytesIO
import base64
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from asn1crypto import x509 as ax509, keys
from pyhanko.sign import signers, fields
from pyhanko.pdf_utils.reader import PdfFileReader
from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
from pyhanko.sign.validation import validate_pdf_signature
from pyhanko.sign.validation.status import SignatureCoverageLevel
from pyhanko.sign.validation.settings import KeyUsageConstraints
from pyhanko_certvalidator import ValidationContext
from pyhanko_certvalidator.registry import SimpleCertificateStore
from lxml import etree
from signxml import methods, SignatureMethod, DigestAlgorithm
from signxml.xades import XAdESSigner,XAdESVerifier,XAdESSignatureConfiguration
import configurador as cfg

LIMIT=20*1024*1024
DS="http://www.w3.org/2000/09/xmldsig#"
def pem(cert):return cert.public_bytes(serialization.Encoding.PEM)
def check(cert,ca,crl):
    _,_,status=cfg.inspect_cert(pem(cert),ca,crl)
    if not cert.extensions.get_extension_for_class(x509.KeyUsage).value.digital_signature:raise ValueError("Uso de firma no permitido")
    return status
def identity(bundle,password,ca,crl):
    key,cert,_=pkcs12.load_key_and_certificates(bundle,password)
    if not isinstance(key,rsa.RSAPrivateKey) or key.key_size<2048 or not cert:raise ValueError("Se necesita un P12 RSA educativo")
    if check(cert,ca,crl)!="Vigente":raise ValueError("Certificado no vigente")
    return key,cert
def bounded(data):
    if not 0<len(data)<=LIMIT:raise ValueError("Tamaño de documento no admitido")
def sign_pdf(data,bundle,password,ca,crl):
    bounded(data);key,cert=identity(bundle,password,ca,crl)
    reader=PdfFileReader(BytesIO(data),strict=True)
    if reader.encrypted or reader.embedded_signatures:raise ValueError("PDF cifrado o previamente firmado no admitido")
    signer=signers.SimpleSigner(signing_cert=ax509.Certificate.load(cert.public_bytes(serialization.Encoding.DER)),signing_key=keys.PrivateKeyInfo.load(key.private_bytes(serialization.Encoding.DER,serialization.PrivateFormat.PKCS8,serialization.NoEncryption())),cert_registry=SimpleCertificateStore())
    writer=IncrementalPdfFileWriter(BytesIO(data))
    output=BytesIO()
    signers.sign_pdf(writer,signers.PdfSignatureMetadata(field_name="Firma360EDU",md_algorithm="sha256",subfilter=fields.SigSeedSubFilter.PADES,reason="Simulación educativa sin validez legal"),signer=signer,new_field_spec=fields.SigFieldSpec(sig_field_name="Firma360EDU"),output=output)
    return output.getvalue()
def verify_pdf(data,ca,crl):
    bounded(data)
    reader=PdfFileReader(BytesIO(data),strict=True)
    if reader.encrypted or len(reader.embedded_signatures)!=1:raise ValueError("Se requiere PDF con una sola firma")
    sig=reader.embedded_signatures[0]
    cert=x509.load_der_x509_certificate(sig.signer_cert.dump())
    root=ax509.Certificate.load(x509.load_pem_x509_certificate(ca).public_bytes(serialization.Encoding.DER))
    # No fetching. CRL is evaluated separately under the pinned private CA policy.
    vc=ValidationContext(trust_roots=[root],allow_fetching=False,revocation_mode="soft-fail")
    result=validate_pdf_signature(sig,signer_validation_context=vc,key_usage_settings=KeyUsageConstraints(key_usage={"digital_signature"}))
    status=check(cert,ca,crl)
    complete=result.coverage==SignatureCoverageLevel.ENTIRE_FILE
    return {"valida":bool(result.intact and result.valid and result.trusted and complete and status=="Vigente"),"integridad":bool(result.intact and result.valid),"cobertura_completa":complete,"estado":status,"titular":cert.subject.rfc4514_string()}
def xml_root(data):
    bounded(data)
    parser=etree.XMLParser(resolve_entities=False,no_network=True,load_dtd=False,huge_tree=False,remove_blank_text=False)
    root=etree.fromstring(data,parser=parser)
    if root.getroottree().docinfo.doctype:raise ValueError("DTD no permitida")
    return root
def sign_xml(data,bundle,password,ca,crl):
    key,cert=identity(bundle,password,ca,crl);root=xml_root(data)
    if root.xpath("descendant-or-self::ds:Signature",namespaces={"ds":DS}):raise ValueError("XML previamente firmado no admitido")
    # Reference the complete document root, not an arbitrary nested element.
    if root.get("Id") is not None or root.get("ID") is not None:raise ValueError("Este perfil educativo exige una raíz sin atributo Id o ID.")
    signed=XAdESSigner(method=methods.enveloped,signature_algorithm="rsa-sha256",digest_algorithm="sha256").sign(root,key=key,cert=[cert])
    return etree.tostring(signed,encoding="UTF-8",xml_declaration=True)
def verify_xml(data,ca,crl):
    root=xml_root(data)
    sigs=root.xpath("descendant-or-self::ds:Signature",namespaces={"ds":DS})
    if len(sigs)!=1 or sigs[0].getparent() is not root:raise ValueError("Se requiere una sola firma directamente bajo la raíz")
    sig=sigs[0]
    refs=sig.xpath("./ds:SignedInfo/ds:Reference",namespaces={"ds":DS})
    if len(refs)!=3 or sum(r.get("URI")=="" for r in refs)!=1 or any(not (r.get("URI","").startswith("#") or r.get("URI")=="") for r in refs):raise ValueError("Referencias XML fuera del perfil")
    if any(t.get("Algorithm") not in (DS+"enveloped-signature","http://www.w3.org/2000/09/xmldsig#enveloped-signature","http://www.w3.org/2006/12/xml-c14n11","http://www.w3.org/TR/2001/REC-xml-c14n-20010315","http://www.w3.org/2001/10/xml-exc-c14n#") for t in sig.xpath("./ds:SignedInfo/ds:Reference/ds:Transforms/ds:Transform",namespaces={"ds":DS})):raise ValueError("Transformación fuera del perfil educativo")
    certs=sig.xpath("./ds:KeyInfo/ds:X509Data/ds:X509Certificate",namespaces={"ds":DS})
    if len(certs)!=1:raise ValueError("Certificado único requerido")
    cert=x509.load_der_x509_certificate(base64.b64decode("".join(certs[0].text.split()),validate=True))
    status=check(cert,ca,crl)
    results=XAdESVerifier().verify(root,x509_cert=pem(cert),expect_config=XAdESSignatureConfiguration(expect_references=3,location="./",signature_methods=frozenset({SignatureMethod.RSA_SHA256}),digest_algorithms=frozenset({DigestAlgorithm.SHA256})))
    if not any(r.signed_xml is not None and r.signed_xml.tag==root.tag for r in results):raise ValueError("No consta firma de la raíz")
    return {"valida":status=="Vigente","integridad":True,"cobertura_completa":True,"estado":status,"titular":cert.subject.rfc4514_string()}
