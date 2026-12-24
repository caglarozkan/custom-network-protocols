"""Generate local-only credentials for the loopback demonstration."""
from datetime import datetime, timedelta, timezone
from ipaddress import ip_address
from pathlib import Path
import os

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID

ROOT = Path(__file__).resolve().parent


def main():
    aes_path = ROOT / "aes.key"
    cert_path = ROOT / "server.crt"
    key_path = ROOT / "server.key"
    if cert_path.exists() != key_path.exists():
        raise SystemExit("Incomplete TLS certificate pair. Remove the remaining file and rerun.")
    if aes_path.exists() and aes_path.stat().st_size != 32:
        raise SystemExit("Existing aes.key is not 32 bytes. Check it before continuing.")
    if not aes_path.exists():
        aes_path.write_bytes(os.urandom(32))
        print("Created aes.key")
    if not key_path.exists():
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
        now = datetime.now(timezone.utc)
        cert = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(subject)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5))
            .not_valid_after(now + timedelta(days=365))
            .add_extension(x509.SubjectAlternativeName([
                x509.DNSName("localhost"), x509.IPAddress(ip_address("127.0.0.1"))
            ]), critical=False)
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .add_extension(x509.KeyUsage(
                digital_signature=True, content_commitment=False,
                key_encipherment=True, data_encipherment=False,
                key_agreement=False, key_cert_sign=True, crl_sign=True,
                encipher_only=False, decipher_only=False
            ), critical=True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(key.public_key()), critical=False)
            .sign(key, hashes.SHA256())
        )
        key_path.write_bytes(key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ))
        cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        print("Created server.crt and server.key")
    for path in (aes_path, key_path):
        if os.name != "nt":
            path.chmod(0o600)
    print("Local demo credentials ready. Existing valid-length files are not overwritten.")


if __name__ == "__main__":
    main()
