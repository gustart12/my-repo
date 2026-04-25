import ssl
from pathlib import Path

from app.config import settings


class TLSManager:
    def __init__(self, cert_dir: str | None = None) -> None:
        self.cert_dir = Path(cert_dir or settings.tls_cert_dir)
        self.cert_dir.mkdir(parents=True, exist_ok=True)

    def has_cert(self, device_id: str) -> bool:
        return (self.cert_dir / f"{device_id}.cert.pem").exists()

    def cert_path(self, device_id: str) -> str:
        return str(self.cert_dir / f"{device_id}.cert.pem")

    def tls_status(self) -> dict:
        cert_path = Path(settings.tls_server_cert) if settings.tls_server_cert else Path("")
        key_path = Path(settings.tls_server_key) if settings.tls_server_key else Path("")
        cert_exists = cert_path.exists() if settings.tls_server_cert else False
        key_exists = key_path.exists() if settings.tls_server_key else False
        enabled = cert_exists and key_exists
        recommendation = (
            "TLS fully configured"
            if enabled
            else "Provide TLS_SERVER_CERT and TLS_SERVER_KEY, then start uvicorn with --ssl-certfile/--ssl-keyfile"
        )
        return {
            "tls_enabled": enabled,
            "min_version": settings.tls_min_version,
            "cert_exists": cert_exists,
            "key_exists": key_exists,
            "recommendation": recommendation,
        }

    def build_server_context(self) -> ssl.SSLContext:
        if not settings.tls_server_cert or not settings.tls_server_key:
            raise ValueError("TLS cert/key not configured")
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        if settings.tls_min_version == "TLSv1.3":
            ctx.minimum_version = ssl.TLSVersion.TLSv1_3
        else:
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(settings.tls_server_cert, settings.tls_server_key)
        return ctx
