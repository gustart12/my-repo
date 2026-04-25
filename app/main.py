from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app import models, schemas
from app.config import settings
from app.database import Base, SessionLocal, engine, ensure_compatible_schema, get_db
from app.services import auth, ids, policy, protocol_adapter
from app.services.cert_service import CertificateAuthority
from app.services.coap_adapter import CoAPBridge
from app.services.jwt_service import create_access_token, decode_access_token
from app.services.mqtt_adapter import MQTTBridge
from app.services.notifier import notify_security_event
from app.services.security_comm import TLSManager

Base.metadata.create_all(bind=engine)
ensure_compatible_schema()

app = FastAPI(title=settings.app_name, version="1.2.0")

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "app" / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

security = HTTPBearer(auto_error=False)
ca = CertificateAuthority()
tls_manager = TLSManager()
mqtt_bridge = MQTTBridge()
coap_bridge = CoAPBridge()


def require_admin(credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Authorization required")
    payload = decode_access_token(credentials.credentials)
    if payload.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin role required")
    return payload


def _ingest_from_bridge(device_id: str, protocol: str, payload: str) -> None:
    db = SessionLocal()
    try:
        device = db.query(models.Device).filter(models.Device.device_id == device_id).first()
        if device is None:
            return
        ids.analyze_traffic(db, device_id, protocol, payload)
    finally:
        db.close()


@app.on_event("startup")
async def startup_event() -> None:
    mqtt_bridge.start(_ingest_from_bridge)
    await coap_bridge.start_server(_ingest_from_bridge)


@app.on_event("shutdown")
def shutdown_event() -> None:
    mqtt_bridge.stop()


@app.get("/", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": settings.app_name,
        "mqtt_enabled": mqtt_bridge.enabled,
        "coap_enabled": coap_bridge.enabled,
    }


@app.get("/api/tls/status", response_model=schemas.TLSStatusOut)
def tls_status(_: dict = Depends(require_admin)) -> schemas.TLSStatusOut:
    return schemas.TLSStatusOut(**tls_manager.tls_status())


@app.post("/api/admin/login", response_model=schemas.TokenOut)
def admin_login(payload: schemas.AdminLoginIn) -> schemas.TokenOut:
    if payload.username != settings.admin_username or payload.password != settings.admin_password:
        raise HTTPException(status_code=401, detail="Invalid admin credentials")
    token = create_access_token(payload.username, role="admin")
    return schemas.TokenOut(access_token=token)


@app.post("/api/devices/register")
def register_device(payload: schemas.DeviceRegisterIn, db: Session = Depends(get_db), _: dict = Depends(require_admin)) -> dict:
    device = auth.register_device(
        db,
        device_id=payload.device_id,
        name=payload.name,
        protocol=payload.protocol,
        cert_fingerprint=payload.cert_fingerprint,
    )
    cert_path, cert_pem = ca.issue_device_certificate(device.device_id)
    return {
        "device_id": device.device_id,
        "token": device.token,
        "cert_path": cert_path,
        "certificate": cert_pem,
    }


@app.post("/api/devices/authenticate")
def authenticate_device(payload: schemas.DeviceAuthIn, db: Session = Depends(get_db)) -> dict:
    if not auth.authenticate_device(db, payload.device_id, payload.token):
        notify_security_event("device_auth_failed", "high", f"Authentication failed for device {payload.device_id}")
        raise HTTPException(status_code=401, detail="Invalid device credentials")
    token = create_access_token(payload.device_id, role="device")
    return {"authenticated": True, "access_token": token, "token_type": "bearer"}


@app.get("/api/devices", response_model=list[schemas.DeviceOut])
def list_devices(db: Session = Depends(get_db), _: dict = Depends(require_admin)):
    return db.query(models.Device).all()


@app.delete("/api/devices/{device_id}")
def delete_device(device_id: str, db: Session = Depends(get_db), _: dict = Depends(require_admin)) -> dict:
    deleted = auth.delete_device(db, device_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Device not found")
    return {"deleted": True, "device_id": device_id}


@app.get("/api/devices/{device_id}/certificate", response_model=schemas.CertificateOut)
def issue_certificate(device_id: str, db: Session = Depends(get_db), _: dict = Depends(require_admin)):
    device = db.query(models.Device).filter(models.Device.device_id == device_id).first()
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    cert_path, cert_pem = ca.issue_device_certificate(device_id)
    return schemas.CertificateOut(device_id=device_id, cert_path=cert_path, cert_pem=cert_pem)


@app.post("/api/events/ingest")
def ingest_event(payload: schemas.IngestEventIn, request: Request, db: Session = Depends(get_db), _: dict = Depends(require_admin)) -> dict:
    device = db.query(models.Device).filter(models.Device.device_id == payload.device_id).first()
    if device is None:
        raise HTTPException(status_code=404, detail="Device not registered")

    source_ip = payload.source_ip or (request.client.host if request.client else None)
    normalized = protocol_adapter.normalize_payload(
        payload.protocol,
        payload.payload,
        payload.device_id,
        source_ip=source_ip,
        topic=payload.topic,
        coap_path=payload.coap_path,
        http_path=payload.http_path,
        http_method=payload.http_method,
    )
    alerts = ids.analyze_traffic(db, payload.device_id, payload.protocol, payload.payload, source_ip=source_ip)

    return {
        "normalized": normalized,
        "alert_count": len(alerts),
        "alerts": [
            {"type": a.event_type, "level": a.level, "desc": a.description, "source_ip": a.source_ip}
            for a in alerts
        ],
    }


@app.post("/api/coap/proxy")
async def coap_proxy(payload: schemas.CoAPProxyIn, _: dict = Depends(require_admin)) -> dict:
    response = await coap_bridge.send(payload.host, payload.path, payload.payload)
    return {"response": response}


@app.post("/api/access/check")
def check_access(payload: schemas.AccessCheckIn, db: Session = Depends(get_db), _: dict = Depends(require_admin)) -> dict:
    allowed = policy.is_allowed(db, payload.source_device_id, payload.target_device_id)
    return {"allowed": allowed}


@app.post("/api/policies", response_model=schemas.PolicyOut)
def create_policy(payload: schemas.PolicyIn, db: Session = Depends(get_db), _: dict = Depends(require_admin)):
    created = policy.create_policy(db, **payload.model_dump())
    return created




@app.put("/api/policies/{policy_id}", response_model=schemas.PolicyOut)
def update_policy(policy_id: int, payload: schemas.PolicyUpdateIn, db: Session = Depends(get_db), _: dict = Depends(require_admin)):
    existing = db.query(models.Policy).filter(models.Policy.id == policy_id).first()
    if existing is None:
        raise HTTPException(status_code=404, detail="Policy not found")

    existing.action = payload.action
    existing.time_window = payload.time_window
    existing.enabled = payload.enabled
    db.commit()
    db.refresh(existing)
    return existing


@app.get("/api/policies", response_model=list[schemas.PolicyOut])
def list_policies(db: Session = Depends(get_db), _: dict = Depends(require_admin)):
    return db.query(models.Policy).order_by(models.Policy.id.desc()).all()


@app.delete("/api/policies/{policy_id}")
def delete_policy(policy_id: int, db: Session = Depends(get_db), _: dict = Depends(require_admin)) -> dict:
    deleted = policy.delete_policy(db, policy_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Policy not found")
    return {"deleted": True, "policy_id": policy_id}


@app.get("/api/alerts", response_model=list[schemas.EventOut])
def list_alerts(db: Session = Depends(get_db), _: dict = Depends(require_admin)):
    return (
        db.query(models.SecurityEvent)
        .filter(models.SecurityEvent.level.in_(["medium", "high"]))
        .order_by(models.SecurityEvent.id.desc())
        .limit(200)
        .all()
    )


@app.get("/api/logs", response_model=list[schemas.EventOut])
def list_logs(db: Session = Depends(get_db), _: dict = Depends(require_admin)):
    return db.query(models.SecurityEvent).order_by(models.SecurityEvent.id.desc()).limit(500).all()
