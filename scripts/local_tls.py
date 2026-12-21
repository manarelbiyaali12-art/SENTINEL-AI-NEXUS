from datetime import datetime, timezone, timedelta
from pathlib import Path
import ipaddress, os, ssl, tempfile
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID

def create(folder):
    folder=Path(folder)
    key=ec.generate_private_key(ec.SECP256R1())
    name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"Sentinel AI local")])
    now=datetime.now(timezone.utc)
    cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name)
          .public_key(key.public_key()).serial_number(x509.random_serial_number())
          .not_valid_before(now-timedelta(minutes=5)).not_valid_after(now+timedelta(days=30))
          .add_extension(x509.BasicConstraints(ca=False,path_length=None),critical=True)
          .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),critical=False)
          .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),critical=False)
          .sign(key,hashes.SHA256()))
    with (folder/'server.key').open('xb') as f:
        f.write(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    (folder/'server.crt').write_bytes(cert.public_bytes(serialization.Encoding.PEM))

def local_tls():
    root=Path(os.environ['LOCALAPPDATA'])/'SentinelAI'/'LocalTLS'
    root.mkdir(parents=True,exist_ok=True)
    crt,key=root/'server.crt',root/'server.key'
    if not crt.exists() and not key.exists():create(root)
    cert=x509.load_pem_x509_certificate(crt.read_bytes())
    if cert.not_valid_after_utc<=datetime.now(timezone.utc):
        raise RuntimeError("Certificat expiré. Renommez le dossier LocalTLS avant de relancer.")
    print('Certificat local auto-signé, non approuvé automatiquement par Windows.',crt)
    print('SHA256',cert.fingerprint(hashes.SHA256()).hex())
    return ['--ssl-keyfile',str(key),'--ssl-certfile',str(crt)],ssl.create_default_context(cafile=str(crt))
