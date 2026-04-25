import re
import subprocess
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app import models
from app.config import settings

WEEKDAY_MAP = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}
TIME_WINDOW_PATTERN = re.compile(r"^([A-Za-z,]+)\s+(\d{2}:\d{2})-(\d{2}:\d{2})$")


def create_policy(db: Session, **kwargs) -> models.Policy:
    policy = models.Policy(**kwargs)
    db.add(policy)
    db.commit()
    db.refresh(policy)

    if settings.enable_iptables:
        apply_policy_to_iptables(policy)

    return policy


def delete_policy(db: Session, policy_id: int) -> bool:
    existing = db.query(models.Policy).filter(models.Policy.id == policy_id).first()
    if existing is None:
        return False
    db.delete(existing)
    db.commit()
    return True


def _in_time_window(rule_window: str | None, now: datetime) -> bool:
    if not rule_window:
        return True
    matched = TIME_WINDOW_PATTERN.match(rule_window.strip())
    if not matched:
        return False

    days_str, begin, end = matched.groups()
    allow_days = {WEEKDAY_MAP[d.strip()] for d in days_str.split(",") if d.strip() in WEEKDAY_MAP}
    if now.weekday() not in allow_days:
        return False

    now_mins = now.hour * 60 + now.minute
    b_h, b_m = map(int, begin.split(":"))
    e_h, e_m = map(int, end.split(":"))
    begin_mins = b_h * 60 + b_m
    end_mins = e_h * 60 + e_m

    # ????????? 23:00-06:00
    if begin_mins <= end_mins:
        return begin_mins <= now_mins <= end_mins
    return now_mins >= begin_mins or now_mins <= end_mins


def is_allowed(db: Session, source_device_id: str, target_device_id: str) -> bool:
    rule: Optional[models.Policy] = (
        db.query(models.Policy)
        .filter(
            models.Policy.source_device_id == source_device_id,
            models.Policy.target_device_id == target_device_id,
            models.Policy.enabled.is_(True),
        )
        .order_by(models.Policy.id.desc())
        .first()
    )
    if rule is None:
        return False

    if not _in_time_window(rule.time_window, datetime.now()):
        return False

    return rule.action == "allow"


def apply_policy_to_iptables(policy: models.Policy) -> None:
    action = "ACCEPT" if policy.action == "allow" else "DROP"
    cmd = [
        "iptables",
        "-A",
        "FORWARD",
        "-m",
        "comment",
        "--comment",
        f"policy:{policy.name}",
        "-j",
        action,
    ]
    subprocess.run(cmd, check=False)
