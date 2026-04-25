#!/usr/bin/env python3
from __future__ import annotations

import os
import time
from pathlib import Path

import requests

BASE_URL = os.getenv("BASE_URL", "https://127.0.0.1:8000")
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
    start = time.time()
    login = req("POST", "/api/admin/login", json={"username": ADMIN_USER, "password": ADMIN_PASS})
    login.raise_for_status()
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    suffix = str(int(time.time()))

    print("[IT-01] auth chain")
    did = f"it-device-{suffix}"
    reg = req("POST", "/api/devices/register", headers=headers, json={"device_id": did, "name": "it", "protocol": "http"})
    reg.raise_for_status()
    dev_token = reg.json()["token"]
    auth_ok = req("POST", "/api/devices/authenticate", json={"device_id": did, "token": dev_token})
    auth_ok.raise_for_status()

    print("[IT-02] ingest -> ids -> alerts")
    ingest = req(
        "POST",
        "/api/events/ingest",
        headers=headers,
        json={
            "device_id": did,
            "protocol": "http",
            "payload": "nmap simulated check",
            "source_ip": "10.0.0.66",
            "http_path": "/it",
            "http_method": "POST",
        },
    )
    ingest.raise_for_status()
    assert ingest.json()["alert_count"] >= 1

    alerts = req("GET", "/api/alerts", headers=headers)
    alerts.raise_for_status()
    assert isinstance(alerts.json(), list)

    print("[IT-03] policy create/check/delete")
    created = req(
        "POST",
        "/api/policies",
        headers=headers,
        json={
            "name": f"it-deny-{suffix}",
            "source_device_id": did,
            "target_device_id": "camera-it",
            "action": "deny",
            "time_window": "Mon,Tue,Wed,Thu,Fri,Sat,Sun 00:00-23:59",
            "enabled": True,
        },
    )
    created.raise_for_status()
    policy_id = created.json()["id"]

    checked = req("POST", "/api/access/check", headers=headers, json={"source_device_id": did, "target_device_id": "camera-it"})
    checked.raise_for_status()
    assert checked.json()["allowed"] is False

    deleted = req("DELETE", f"/api/policies/{policy_id}", headers=headers)
    deleted.raise_for_status()

    print("[IT-04] device delete cleanup")
    dev_deleted = req("DELETE", f"/api/devices/{did}", headers=headers)
    dev_deleted.raise_for_status()

    elapsed = round(time.time() - start, 2)
    print(f"Integration tests passed in {elapsed}s")


if __name__ == "__main__":
    main()
