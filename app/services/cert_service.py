from datetime import datetime, timedelta
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from app.config import settings


class CertificateAuthority:
    def __init__(self) -> None:
        self.base_dir = Path(settings.tls_cert_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.ca_key_path = self.base_dir / "ca.key.pem"
        self.ca_cert_path = self.base_dir / "ca.cert.pem"
        self._ensure_ca()

    def _ensure_ca(self) -> None:
        if self.ca_key_path.exists() and self.ca_cert_path.exists():
            return

        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        subject = issuer = x509.Name([
            x509.NameAttribute(NameOID.COUNTRY_NAME, "CN"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "SmartHomeGateway"),
            x509.NameAttribute(NameOID.COMMON_NAME, settings.ca_common_name),
        ])
        cert = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(issuer)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(datetime.utcnow())
            .not_valid_after(datetime.utcnow() + timedelta(days=3650))
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
            .sign(private_key=key, algorithm=hashes.SHA256())
        )

        self.ca_key_path.write_bytes(
            key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption(),
            )
        )
        self.ca_cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))

    def issue_device_certificate(self, device_id: str) -> tuple[str, str]:
        ca_key = serialization.load_pem_private_key(self.ca_key_path.read_bytes(), password=None)
        ca_cert = x509.load_pem_x509_certificate(self.ca_cert_path.read_bytes())

        dev_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        dev_subject = x509.Name([
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "SmartHomeDevice"),
            x509.NameAttribute(NameOID.COMMON_NAME, device_id),
        ])
        dev_cert = (
            x509.CertificateBuilder()
            .subject_name(dev_subject)
            .issuer_name(ca_cert.subject)
            .public_key(dev_key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(datetime.utcnow())
            .not_valid_after(datetime.utcnow() + timedelta(days=365))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(device_id)]), critical=False)
            .sign(private_key=ca_key, algorithm=hashes.SHA256())
        )

        device_key_path = self.base_dir / f"{device_id}.key.pem"
        device_cert_path = self.base_dir / f"{device_id}.cert.pem"
        device_key_path.write_bytes(
            dev_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption(),
            )
        )
        cert_pem = dev_cert.public_bytes(serialization.Encoding.PEM).decode("utf-8")
        device_cert_path.write_text(cert_pem, encoding="utf-8")
        return str(device_cert_path), cert_pem
