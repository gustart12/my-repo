from sqlalchemy.orm import Session

from app import models


def log_event(db: Session, event_type: str, level: str, description: str, source_device_id: str | None = None) -> models.SecurityEvent:
    event = models.SecurityEvent(
        event_type=event_type,
        level=level,
        source_device_id=source_device_id,
        description=description,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event
