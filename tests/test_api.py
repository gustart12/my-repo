import os
import time
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_gateway.db")
os.environ.setdefault("ADMIN_USERNAME", "admin")
os.environ.setdefault("ADMIN_PASSWORD", "admin123")

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def _admin_token() -> str:
    resp = client.post("/api/admin/login", json={"username": "admin", "password": "admin123"})
    assert resp.status_code == 200
    return resp.json()["access_token"]


def _suffix() -> str:
    return str(int(time.time() * 1000))


def test_device_auth_success_and_failure():
    token = _admin_token()
    headers = {"Authorization": f"Bearer {token}"}
    did = f"lamp-{_suffix()}"

    reg = client.post("/api/devices/register", json={"device_id": did, "name": "lamp", "protocol": "mqtt"}, headers=headers)
    assert reg.status_code == 200
    dev_token = reg.json()["token"]

    ok = client.post("/api/devices/authenticate", json={"device_id": did, "token": dev_token})
    assert ok.status_code == 200

    bad = client.post("/api/devices/authenticate", json={"device_id": did, "token": "fake-token"})
    assert bad.status_code == 401


def test_protocol_normalization_and_ids_alerts():
    token = _admin_token()
    headers = {"Authorization": f"Bearer {token}"}
    did = f"cam-{_suffix()}"

    client.post("/api/devices/register", json={"device_id": did, "name": "camera", "protocol": "http"}, headers=headers)
    ingest = client.post(
        "/api/events/ingest",
        json={
            "device_id": did,
            "protocol": "http",
            "payload": "nmap scan detected",
            "source_ip": "10.0.0.23",
            "http_path": "/upload",
            "http_method": "POST",
        },
        headers=headers,
    )
    assert ingest.status_code == 200
    assert ingest.json()["alert_count"] >= 1


def test_policy_access_control():
    token = _admin_token()
    headers = {"Authorization": f"Bearer {token}"}
    pfx = _suffix()

    client.post(
        "/api/policies",
        json={
            "name": f"lock-only-{pfx}",
            "source_device_id": "lock-1",
            "target_device_id": "gateway",
            "action": "allow",
            "time_window": "Mon,Tue,Wed,Thu,Fri,Sat,Sun 00:00-23:59",
            "enabled": True,
        },
        headers=headers,
    )

    check = client.post("/api/access/check", json={"source_device_id": "lock-1", "target_device_id": "gateway"}, headers=headers)
    assert check.status_code == 200
    assert check.json()["allowed"] is True


def test_tls_status_endpoint():
    token = _admin_token()
    headers = {"Authorization": f"Bearer {token}"}
    status = client.get("/api/tls/status", headers=headers)
    assert status.status_code == 200
    assert "tls_enabled" in status.json()


def test_device_delete_endpoint():
    token = _admin_token()
    headers = {"Authorization": f"Bearer {token}"}
    did = f"del-lamp-{_suffix()}"

    reg = client.post("/api/devices/register", json={"device_id": did, "name": "delete-lamp", "protocol": "http"}, headers=headers)
    assert reg.status_code == 200

    deleted = client.delete(f"/api/devices/{did}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    devices = client.get("/api/devices", headers=headers)
    assert devices.status_code == 200
    assert all(d["device_id"] != did for d in devices.json())


def test_policy_delete_endpoint():
    token = _admin_token()
    headers = {"Authorization": f"Bearer {token}"}
    pfx = _suffix()
    created = client.post(
        "/api/policies",
        json={
            "name": f"delete-me-{pfx}",
            "source_device_id": "lock-delete",
            "target_device_id": "gateway",
            "action": "deny",
            "time_window": "Mon,Tue,Wed,Thu,Fri,Sat,Sun 00:00-23:59",
            "enabled": True,
        },
        headers=headers,
    )
    assert created.status_code == 200
    pid = created.json()["id"]

    deleted = client.delete(f"/api/policies/{pid}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    policies = client.get("/api/policies", headers=headers)
    assert policies.status_code == 200
    assert all(p["id"] != pid for p in policies.json())


def test_frontend_alerts_auto_refresh_enabled():
    content = Path("app/static/index.html").read_text(encoding="utf-8")
    assert "/api/alerts" in content
    assert "setInterval(" in content
    assert "startAlertsAutoRefresh" in content


def test_mail_alert_is_disabled_by_design():
    notifier_source = Path("app/services/notifier.py").read_text(encoding="utf-8")
    assert "Mail alert feature is intentionally disabled." in notifier_source
