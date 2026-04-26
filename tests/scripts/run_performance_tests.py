#!/usr/bin/env python3
from __future__ import annotations

import os
import statistics
import time
from pathlib import Path

import requests

BASE_URL = os.getenv("BASE_URL", "https://127.0.0.1:8000")
ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PASS = os.getenv("ADMIN_PASS", "admin")
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "45"))
ROUNDS = int(os.getenv("PERF_ROUNDS", "30"))
_MKCERT_CA = Path.home() / "AppData" / "Local" / "mkcert" / "rootCA.pem"
VERIFY_TLS = (
    os.getenv("REQUESTS_CA_BUNDLE")
    or (_MKCERT_CA.as_posix() if BASE_URL.startswith("https://") and _MKCERT_CA.exists() else True)
)


def req(method: str, path: str, **kwargs):
    return requests.request(method, f"{BASE_URL}{path}", timeout=REQUEST_TIMEOUT, verify=VERIFY_TLS, **kwargs)


def _latency_ms(fn) -> float:
    t0 = time.perf_counter()
    fn()
    return (time.perf_counter() - t0) * 1000


def _benchmark(path: str, rounds: int, headers: dict | None = None) -> tuple[list[float], float]:
    t0 = time.perf_counter()
    latencies = [_latency_ms(lambda: req("GET", path, headers=headers).raise_for_status()) for _ in range(rounds)]
    elapsed = time.perf_counter() - t0
    rps = rounds / elapsed if elapsed > 0 else 0.0
    return latencies, rps


def main() -> None:
    login = req("POST", "/api/admin/login", json={"username": ADMIN_USER, "password": ADMIN_PASS})
    login.raise_for_status()
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    print(f"Running performance sampling, rounds={ROUNDS}")

    health_lat, health_rps = _benchmark("/health", ROUNDS)
    devices_lat, devices_rps = _benchmark("/api/devices", ROUNDS, headers=headers)
    alerts_lat, alerts_rps = _benchmark("/api/alerts", ROUNDS, headers=headers)

    def summary(name: str, data: list[float], rps: float) -> None:
        p95 = sorted(data)[max(0, int(len(data) * 0.95) - 1)]
        p99 = sorted(data)[max(0, int(len(data) * 0.99) - 1)]
        print(
            f"{name}: avg={statistics.mean(data):.2f}ms "
            f"p95={p95:.2f}ms p99={p99:.2f}ms max={max(data):.2f}ms "
            f"rps={rps:.2f}"
        )

    summary("GET /health", health_lat, health_rps)
    summary("GET /api/devices", devices_lat, devices_rps)
    summary("GET /api/alerts", alerts_lat, alerts_rps)

    # Alert visibility latency: from ingest to alert list growth
    suffix = str(int(time.time()))
    did = f"perf-device-{suffix}"
    reg = req("POST", "/api/devices/register", headers=headers, json={"device_id": did, "name": "perf", "protocol": "http"})
    reg.raise_for_status()
    before = req("GET", "/api/alerts", headers=headers)
    before.raise_for_status()
    before_count = len(before.json())
    t_ingest = time.perf_counter()
    ingest = req(
        "POST",
        "/api/events/ingest",
        headers=headers,
        json={
            "device_id": did,
            "protocol": "http",
            "payload": "nmap perf sample",
            "source_ip": "10.0.0.200",
            "http_path": "/perf",
            "http_method": "POST",
        },
    )
    ingest.raise_for_status()
    visible_latency_ms = -1.0
    for _ in range(10):
        current = req("GET", "/api/alerts", headers=headers)
        current.raise_for_status()
        if len(current.json()) > before_count:
            visible_latency_ms = (time.perf_counter() - t_ingest) * 1000
            break
        time.sleep(0.2)
    print(f"Alert visibility latency: {visible_latency_ms:.2f}ms")

    req("DELETE", f"/api/devices/{did}", headers=headers).raise_for_status()
    print("Performance sampling completed.")


if __name__ == "__main__":
    main()
