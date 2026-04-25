#!/usr/bin/env bash
set -euo pipefail

GATEWAY_IP="${GATEWAY_IP:-127.0.0.1}"

# TC-05 attack simulation helpers (requires tools installed on test host)
echo "[Attack] nmap port scan"
nmap -sS -p- "${GATEWAY_IP}" || true

echo "[Attack] hping3 DoS simulation (10 packets)"
sudo hping3 -S -p 8000 -c 10 "${GATEWAY_IP}" || true

echo "[Attack] MQTT bruteforce payload simulation through ingest API"
curl -s -X POST "http://${GATEWAY_IP}:8000/api/events/ingest" -H "Content-Type: application/json" -H "Authorization: Bearer ${ADMIN_JWT}" -d '{"device_id":"test-light-1","protocol":"mqtt","payload":"mqtt bruteforce attempt"}' || true

echo "Attack simulation complete. Query /api/alerts to verify detection latency and source IP records."
