import secrets

from sqlalchemy.orm import Session

from app import models


def register_device(db: Session, device_id: str, name: str, protocol: str, cert_fingerprint: str | None) -> models.Device:
    existing = db.query(models.Device).filter(models.Device.device_id == device_id).first()
    if existing:
        return existing

    token = secrets.token_urlsafe(24)
    device = models.Device(
        device_id=device_id,
        name=name,
        protocol=protocol,
        token=token,
        cert_fingerprint=cert_fingerprint,
    )
    db.add(device)
    db.commit()
    db.refresh(device)
    return device


def authenticate_device(db: Session, device_id: str, token: str) -> bool:
    device = db.query(models.Device).filter(models.Device.device_id == device_id, models.Device.is_active.is_(True)).first()
    if not device:
        return False
    return secrets.compare_digest(device.token, token)


def delete_device(db: Session, device_id: str) -> bool:
    device = db.query(models.Device).filter(models.Device.device_id == device_id).first()
    if device is None:
        return False

    # Remove associated runtime data to avoid stale records.
    db.query(models.Policy).filter(
        (models.Policy.source_device_id == device_id) | (models.Policy.target_device_id == device_id)
    ).delete(synchronize_session=False)
    db.query(models.TrafficStat).filter(models.TrafficStat.device_id == device_id).delete(synchronize_session=False)

    db.delete(device)
    db.commit()
    return True
