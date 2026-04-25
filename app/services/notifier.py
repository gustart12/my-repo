import requests

from app.config import settings


def _push_email(subject: str, content: str) -> None:
    # Mail alert feature is intentionally disabled.
    _ = subject, content
    return


def _push_wecom(content: str) -> None:
    if not settings.wecom_enabled or not settings.wecom_webhook:
        return
    requests.post(settings.wecom_webhook, json={"msgtype": "text", "text": {"content": content}}, timeout=8)


def notify_security_event(event_type: str, level: str, description: str) -> None:
    title = f"[Gateway][{level.upper()}] {event_type}"
    body = f"event: {event_type}\nlevel: {level}\ndescription: {description}"
    try:
        _push_email(title, body)
    except Exception:
        pass
    try:
        _push_wecom(f"{title}\n{description}")
    except Exception:
        pass
