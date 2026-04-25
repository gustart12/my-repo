# Gateway Test Plan and Scripts

## Scope Mapping

### Existing API regression
- Device authentication: `tests/test_api.py::test_device_auth_success_and_failure`
- Protocol adaptation + IDS trigger: `tests/test_api.py::test_protocol_normalization_and_ids_alerts`
- Policy access decision: `tests/test_api.py::test_policy_access_control`
- TLS status endpoint: `tests/test_api.py::test_tls_status_endpoint`

### New/changed features to validate
- Device delete API: `DELETE /api/devices/{device_id}`
- Policy delete API: `DELETE /api/policies/{policy_id}`
- Frontend alerts auto refresh (setInterval polling): `app/static/index.html`
- HTTPS + mkcert test path (`REQUESTS_CA_BUNDLE` / auto CA fallback in scripts)
- Mail alert disabled by design (`app/services/notifier.py`)

### Script coverage
- Functional API flow: `tests/scripts/run_functional_tests.py`
- Attack + alerts refresh verification: `tests/scripts/test_alert_refresh.py`
- IDS attack simulation (LAN tool required): `tests/scripts/attack_simulation.sh`
- Raspberry Pi resource monitor: `tests/scripts/resource_monitor.sh`
- Raspberry Pi post-deployment health check: `scripts/rpi_postcheck.sh`

## Run
```bash
# 1) API regression (local test DB)
pytest -q tests/test_api.py

# 2) Functional flow over HTTPS (service must be running)
# Windows PowerShell example:
$env:BASE_URL="https://127.0.0.1:8000"
$env:ADMIN_USER="admin"
$env:ADMIN_PASS="admin"
$env:REQUEST_TIMEOUT="45"
python tests/scripts/run_functional_tests.py

# 3) Attack trigger + frontend alerts refresh check
$env:GATEWAY_ADMIN_USERNAME="admin"
$env:GATEWAY_ADMIN_PASSWORD="admin"
python tests/scripts/test_alert_refresh.py --base-url https://127.0.0.1:8000

# 4) Optional: real LAN attack simulation (requires nmap/hping3)
chmod +x tests/scripts/attack_simulation.sh
ADMIN_JWT=<admin_token> ./tests/scripts/attack_simulation.sh

# 5) Optional: resource monitor during stress test
chmod +x tests/scripts/resource_monitor.sh
./tests/scripts/resource_monitor.sh

# 6) Raspberry Pi post-deployment checks
sed -i 's/\r$//' scripts/rpi_postcheck.sh
chmod +x scripts/rpi_postcheck.sh
./scripts/rpi_postcheck.sh
```

## Acceptance Criteria
- Auth path: legal device auth `200`, illegal auth `401`
- Ingest path: normalized payload returned, IDS can generate alerts
- TLS status path: `tls_enabled=true`, `cert_exists=true`, `key_exists=true` in HTTPS run
- Device delete path: deletion returns `200`, device no longer appears in `/api/devices`
- Policy delete path: deletion returns `200`, policy no longer appears in `/api/policies`
- Frontend alerts: auto polling exists and alert list can update without manual refresh
- Raspberry Pi deployment: service active + port 8000 listening + `/health` and `/docs` reachable
