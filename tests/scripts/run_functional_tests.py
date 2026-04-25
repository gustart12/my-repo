#!/usr/bin/env python3
import json
import os
import time
from pathlib import Path

import requests

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8000")
ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PASS = os.getenv("ADMIN_PASS", "admin123")
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "30"))
_MKCERT_CA = Path.home() / "AppData" / "Local" / "mkcert" / "rootCA.pem"
VERIFY_TLS = (
    os.getenv("REQUESTS_CA_BUNDLE")
    or (_MKCERT_CA.as_posix() if BASE_URL.startswith("https://") and _MKCERT_CA.exists() else True)
)


def req(method: str, path: str, **kwargs):
    r = requests.request(method, f"{BASE_URL}{path}", timeout=REQUEST_TIMEOUT, verify=VERIFY_TLS, **kwargs)
    return r


def main():
    suffix = str(int(time.time()))
    print("[TC-01/02] Device auth tests")
    login = req("POST", "/api/admin/login", json={"username": ADMIN_USER, "password": ADMIN_PASS})
    login.raise_for_status()
    admin_token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    device_id = f"test-light-{suffix}"
    reg = req("POST", "/api/devices/register", headers=headers, json={"device_id": device_id, "name": "light", "protocol": "mqtt"})
    reg.raise_for_status()
    device_token = reg.json()["token"]

    ok = req("POST", "/api/devices/authenticate", json={"device_id": device_id, "token": device_token})
    bad = req("POST", "/api/devices/authenticate", json={"device_id": "unknown", "token": "fake"})
    print("legal device auth status:", ok.status_code)
    print("illegal device auth status:", bad.status_code)

    print("[TC-03] Protocol adapter test")
    ingest = req(
        "POST",
        "/api/events/ingest",
        headers=headers,
        json={
            "device_id": device_id,
            "protocol": "mqtt",
            "payload": json.dumps({"temp": 25}),
            "topic": f"home/{device_id}/telemetry",
            "source_ip": "10.0.0.20",
        },
    )
    ingest.raise_for_status()
    print(json.dumps(ingest.json(), ensure_ascii=False, indent=2))

    print("[TC-04] TLS status check")
    tls = req("GET", "/api/tls/status", headers=headers)
    tls.raise_for_status()
    print(json.dumps(tls.json(), ensure_ascii=False, indent=2))

    print("[TC-06] Policy check")
    policy_name = f"deny-light-camera-{suffix}"
    req(
        "POST",
        "/api/policies",
        headers=headers,
        json={
            "name": policy_name,
            "source_device_id": device_id,
            "target_device_id": "cam-9",
            "action": "deny",
            "time_window": "Mon,Tue,Wed,Thu,Fri,Sat,Sun 00:00-23:59",
            "enabled": True,
        },
    ).raise_for_status()
    check = req("POST", "/api/access/check", headers=headers, json={"source_device_id": device_id, "target_device_id": "cam-9"})
    check.raise_for_status()
    print(json.dumps(check.json(), ensure_ascii=False, indent=2))

    print("[TC-07] Device delete check")
    delete_device = req("DELETE", f"/api/devices/{device_id}", headers=headers)
    delete_device.raise_for_status()
    print(json.dumps(delete_device.json(), ensure_ascii=False, indent=2))

    print("[TC-08] Policy delete check")
    created_policy = req(
        "POST",
        "/api/policies",
        headers=headers,
        json={
            "name": f"delete-policy-{suffix}",
            "source_device_id": "test-src",
            "target_device_id": "test-target",
            "action": "deny",
            "time_window": "Mon,Tue,Wed,Thu,Fri,Sat,Sun 00:00-23:59",
            "enabled": True,
        },
    )
    created_policy.raise_for_status()
    pid = created_policy.json()["id"]
    delete_policy = req("DELETE", f"/api/policies/{pid}", headers=headers)
    delete_policy.raise_for_status()
    print(json.dumps(delete_policy.json(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
