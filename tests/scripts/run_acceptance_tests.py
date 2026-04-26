#!/usr/bin/env python3
from __future__ import annotations

import os
from pathlib import Path

import requests

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8000")
ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PASS = os.getenv("ADMIN_PASS", "admin")
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "45"))
_MKCERT_CA = Path.home() / "AppData" / "Local" / "mkcert" / "rootCA.pem"
VERIFY_TLS = (
    os.getenv("REQUESTS_CA_BUNDLE")
    or (_MKCERT_CA.as_posix() if BASE_URL.startswith("https://") and _MKCERT_CA.exists() else True)
)


def req(method: str, path: str, **kwargs):
    return requests.request(method, f"{BASE_URL}{path}", timeout=REQUEST_TIMEOUT, verify=VERIFY_TLS, **kwargs)


def main() -> None:
    print("[AT-01] service health")
    health = req("GET", "/health")
    health.raise_for_status()
    assert health.json().get("status") == "ok"

    print("[AT-02] admin auth")
    login = req("POST", "/api/admin/login", json={"username": ADMIN_USER, "password": ADMIN_PASS})
    login.raise_for_status()
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    print("[AT-03] tls status")
    tls = req("GET", "/api/tls/status", headers=headers)
    tls.raise_for_status()
    tls_json = tls.json()
    assert "tls_enabled" in tls_json

    print("[AT-04] lifecycle checks")
    did = "at-device"
    reg = req("POST", "/api/devices/register", headers=headers, json={"device_id": did, "name": "acceptance", "protocol": "http"})
    reg.raise_for_status()
    dev_token = reg.json()["token"]
    dev_auth = req("POST", "/api/devices/authenticate", json={"device_id": did, "token": dev_token})
    dev_auth.raise_for_status()
    ingest = req(
        "POST",
        "/api/events/ingest",
        headers=headers,
        json={
            "device_id": did,
            "protocol": "http",
            "payload": "nmap acceptance check",
            "source_ip": "10.0.0.88",
            "http_path": "/acceptance",
            "http_method": "POST",
        },
    )
    ingest.raise_for_status()
    assert ingest.json().get("alert_count", 0) >= 1

    policies = req("GET", "/api/policies", headers=headers)
    policies.raise_for_status()
    assert isinstance(policies.json(), list)
    devices = req("GET", "/api/devices", headers=headers)
    devices.raise_for_status()
    assert any(d.get("device_id") == did for d in devices.json())
    alerts = req("GET", "/api/alerts", headers=headers)
    alerts.raise_for_status()
    assert isinstance(alerts.json(), list)
    logs = req("GET", "/api/logs", headers=headers)
    logs.raise_for_status()
    assert isinstance(logs.json(), list)

    print("[AT-05] frontend static capability checks")
    frontend = Path("app/static/index.html").read_text(encoding="utf-8")
    assert "deleteDevice()" in frontend
    assert "deletePolicy()" in frontend
    assert "startAlertsAutoRefresh" in frontend

    print("[AT-06] notification policy check")
    notifier = Path("app/services/notifier.py").read_text(encoding="utf-8")
    assert "Mail alert feature is intentionally disabled." in notifier

    req("DELETE", f"/api/devices/{did}", headers=headers).raise_for_status()
    print("Acceptance checks passed.")


if __name__ == "__main__":
    main()
