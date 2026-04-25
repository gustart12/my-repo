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


def main() -> None:
    login = req("POST", "/api/admin/login", json={"username": ADMIN_USER, "password": ADMIN_PASS})
    login.raise_for_status()
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    print(f"Running performance sampling, rounds={ROUNDS}")

    health_lat = [_latency_ms(lambda: req("GET", "/health").raise_for_status()) for _ in range(ROUNDS)]
    devices_lat = [_latency_ms(lambda: req("GET", "/api/devices", headers=headers).raise_for_status()) for _ in range(ROUNDS)]
    alerts_lat = [_latency_ms(lambda: req("GET", "/api/alerts", headers=headers).raise_for_status()) for _ in range(ROUNDS)]

    def summary(name: str, data: list[float]) -> None:
        p95 = sorted(data)[max(0, int(len(data) * 0.95) - 1)]
        print(
            f"{name}: avg={statistics.mean(data):.2f}ms "
            f"p95={p95:.2f}ms max={max(data):.2f}ms"
        )

    summary("GET /health", health_lat)
    summary("GET /api/devices", devices_lat)
    summary("GET /api/alerts", alerts_lat)
    print("Performance sampling completed.")


if __name__ == "__main__":
    main()
