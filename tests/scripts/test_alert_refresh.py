#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Any

import requests

_MKCERT_CA = Path.home() / "AppData" / "Local" / "mkcert" / "rootCA.pem"
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "30"))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Simulate an attack event and verify whether alerts can auto-refresh on frontend."
    )
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="Gateway base URL")
    parser.add_argument(
        "--admin-username",
        default=os.getenv("GATEWAY_ADMIN_USERNAME", "admin"),
        help="Admin username",
    )
    parser.add_argument(
        "--admin-password",
        default=os.getenv("GATEWAY_ADMIN_PASSWORD", "admin123"),
        help="Admin password",
    )
    parser.add_argument(
        "--frontend-file",
        default="app/static/index.html",
        help="Frontend file used for static auto-refresh check",
    )
    parser.add_argument("--device-id", default="attack-test-device", help="Test device id")
    parser.add_argument("--device-name", default="Attack Test Device", help="Test device name")
    parser.add_argument("--protocol", default="http", choices=["http", "mqtt", "coap"], help="Device protocol")
    parser.add_argument("--wait-seconds", type=float, default=1.0, help="Wait after event ingestion")
    return parser.parse_args()


def resolve_tls_verify(base_url: str) -> bool | str:
    env_ca = os.getenv("REQUESTS_CA_BUNDLE")
    if env_ca:
        return env_ca
    if base_url.startswith("https://") and _MKCERT_CA.exists():
        return _MKCERT_CA.as_posix()
    return True


def login(base_url: str, username: str, password: str) -> str:
    verify_tls = resolve_tls_verify(base_url)
    resp = requests.post(
        f"{base_url}/api/admin/login",
        json={"username": username, "password": password},
        timeout=REQUEST_TIMEOUT,
        verify=verify_tls,
    )
    if resp.status_code == 401:
        raise RuntimeError(
            "Admin login failed (401). Please set correct credentials via "
            "--admin-username/--admin-password or env "
            "GATEWAY_ADMIN_USERNAME/GATEWAY_ADMIN_PASSWORD."
        )
    resp.raise_for_status()
    data = resp.json()
    return data["access_token"]


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def ensure_device(base_url: str, token: str, device_id: str, name: str, protocol: str) -> None:
    verify_tls = resolve_tls_verify(base_url)
    payload = {"device_id": device_id, "name": name, "protocol": protocol}
    resp = requests.post(
        f"{base_url}/api/devices/register",
        json=payload,
        headers=auth_headers(token),
        timeout=REQUEST_TIMEOUT,
        verify=verify_tls,
    )
    # If device already exists, registration may fail; ignore this case.
    if resp.status_code in (200, 201):
        return
    data: dict[str, Any]
    try:
        data = resp.json()
    except Exception:
        data = {"detail": resp.text}
    detail = str(data.get("detail", "")).lower()
    if "already" in detail or "exist" in detail or resp.status_code == 409:
        return
    resp.raise_for_status()


def get_alerts(base_url: str, token: str) -> list[dict[str, Any]]:
    verify_tls = resolve_tls_verify(base_url)
    resp = requests.get(
        f"{base_url}/api/alerts",
        headers=auth_headers(token),
        timeout=REQUEST_TIMEOUT,
        verify=verify_tls,
    )
    resp.raise_for_status()
    data = resp.json()
    if not isinstance(data, list):
        raise RuntimeError(f"/api/alerts expected list, got: {type(data)}")
    return data


def trigger_attack_event(base_url: str, token: str, device_id: str) -> None:
    verify_tls = resolve_tls_verify(base_url)
    payload = {
        "device_id": device_id,
        "protocol": "http",
        "payload": '{"cmd":"nmap -sS 192.168.1.1"}',
        "source_ip": "10.10.10.66",
        "http_path": "/probe",
        "http_method": "POST",
    }
    resp = requests.post(
        f"{base_url}/api/events/ingest",
        json=payload,
        headers=auth_headers(token),
        timeout=REQUEST_TIMEOUT,
        verify=verify_tls,
    )
    resp.raise_for_status()


def check_frontend_auto_refresh(frontend_file: str) -> tuple[bool, str]:
    content = Path(frontend_file).read_text(encoding="utf-8")
    has_alert_endpoint = "/api/alerts" in content
    has_set_interval = "setInterval(" in content
    has_interval_alert_polling = "setInterval" in content and "/api/alerts" in content

    if has_interval_alert_polling:
        return True, "Found setInterval-based alert polling in frontend code."
    if has_alert_endpoint and not has_set_interval:
        return False, "Frontend has /api/alerts load, but no setInterval polling; refresh appears manual."
    return False, "Could not find explicit auto-refresh polling logic for alerts."


def main() -> None:
    args = parse_args()
    token = login(args.base_url, args.admin_username, args.admin_password)

    ensure_device(args.base_url, token, args.device_id, args.device_name, args.protocol)
    before_alerts = get_alerts(args.base_url, token)
    before_count = len(before_alerts)

    trigger_attack_event(args.base_url, token, args.device_id)
    time.sleep(args.wait_seconds)

    after_alerts = get_alerts(args.base_url, token)
    after_count = len(after_alerts)
    backend_updated = after_count > before_count

    auto_refresh, reason = check_frontend_auto_refresh(args.frontend_file)

    result = {
        "backend_alerts_before": before_count,
        "backend_alerts_after": after_count,
        "backend_alert_generated": backend_updated,
        "frontend_auto_refresh": auto_refresh,
        "frontend_check_reason": reason,
        "conclusion": (
            "Backend alert updated, but frontend alerts are not auto-refreshing."
            if backend_updated and not auto_refresh
            else "Frontend auto-refresh may be enabled."
            if auto_refresh
            else "No new backend alert observed; verify service status and credentials."
        ),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
