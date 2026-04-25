from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app import models
from app.config import settings
from app.services import notifier

SUSPICIOUS_KEYWORDS = ["nmap", "masscan", "flood", "syn", "../", "drop table", "bruteforce", "hping3"]


def analyze_traffic(
    db: Session,
    device_id: str,
    protocol: str,
    payload: str,
    source_ip: str | None = None,
) -> list[models.SecurityEvent]:
    alerts: list[models.SecurityEvent] = []

    stat = db.query(models.TrafficStat).filter(models.TrafficStat.device_id == device_id).first()
    if stat is None:
        stat = models.TrafficStat(device_id=device_id, protocol=protocol, request_count=1)
        db.add(stat)
    else:
        stat.request_count += 1
        stat.last_seen_at = datetime.utcnow()

    lowered = payload.lower()
    for word in SUSPICIOUS_KEYWORDS:
        if word in lowered:
            event_type = "payload_suspicious"
            if word in {"nmap", "masscan"}:
                event_type = "port_scan_detected"
            elif word in {"flood", "syn", "hping3"}:
                event_type = "dos_detected"
            elif word == "bruteforce":
                event_type = "mqtt_bruteforce_detected"

            alerts.append(
                models.SecurityEvent(
                    event_type=event_type,
                    level="high",
                    source_device_id=device_id,
                    source_ip=source_ip,
                    description=f"Payload contains suspicious keyword: {word}",
                    raw_payload=payload[:1000],
                )
            )
            break

    window_start = datetime.utcnow() - timedelta(seconds=settings.ids_window_seconds)
    recent_count = (
        db.query(models.TrafficStat)
        .filter(models.TrafficStat.last_seen_at >= window_start)
        .with_entities(models.TrafficStat.request_count)
        .all()
    )
    total_recent = sum(x[0] for x in recent_count)
    if total_recent > settings.ids_request_threshold:
        alerts.append(
            models.SecurityEvent(
                event_type="traffic_anomaly",
                level="medium",
                source_device_id=device_id,
                source_ip=source_ip,
                description=f"Recent request volume too high: {total_recent}",
                raw_payload=None,
            )
        )

    for alert in alerts:
        db.add(alert)

    db.commit()

    for alert in alerts:
        desc = f"{alert.description}; source_ip={alert.source_ip or 'unknown'}"
        notifier.notify_security_event(alert.event_type, alert.level, desc)

    return alerts
