# Smart Home Gateway Test Report

## 1. Basic Information
- Project: Smart Home Security Gateway
- Generated At: 2026-04-25 21:18:00
- Test Endpoint: https://127.0.0.1:8000
- Test Type: unit + functional + integration + performance + acceptance

## 2. Test Scope
Covered in this run:
- Device authentication
- Protocol normalization (MQTT/HTTP path)
- TLS status validation endpoint
- Policy and access control
- IDS trigger path (keyword-based)
- Device delete API
- Policy delete API
- Frontend alerts auto refresh capability check

Not covered in this run:
- Real attack simulation timing SLA (nmap/hping3 on target LAN)
- Raspberry Pi resource and latency benchmark under high load

## 3. Execution Summary

### 3.1 Pytest Suite
- Command: python -m pytest -q tests/test_api.py
- Result: PASS
- Details: 8 passed

Validated tests:
- test_device_auth_success_and_failure
- test_protocol_normalization_and_ids_alerts
- test_policy_access_control
- test_tls_status_endpoint
- test_device_delete_endpoint
- test_policy_delete_endpoint
- test_frontend_alerts_auto_refresh_enabled
- test_mail_alert_is_disabled_by_design

### 3.2 Functional Script
- Command: python tests/scripts/run_functional_tests.py
- Result: PASS

Observed outputs:
- TC-01 legal device auth: HTTP 200
- TC-02 illegal device rejected: HTTP 401
- TC-03 protocol normalization: unified JSON returned with meta fields
- TC-04 TLS status endpoint: reachable, `tls_enabled=true`, `cert_exists=true`, `key_exists=true`
- TC-06 policy check: allowed=false for deny rule
- TC-07 device delete check: deleted=true
- TC-08 policy delete check: deleted=true

### 3.3 Alerts Auto Refresh Script
- Command: python tests/scripts/test_alert_refresh.py --base-url https://127.0.0.1:8000
- Result: PASS

Observed outputs:
- backend_alert_generated: true
- frontend_auto_refresh: true
- conclusion: Frontend auto-refresh may be enabled

### 3.4 Device Delete API Verification
- Method: create temp device -> DELETE `/api/devices/{device_id}` -> query `/api/devices`
- Result: PASS
- Evidence:
  - delete_status: 200
  - exists_after_delete: False

### 3.5 Policy Delete API Verification
- Method: create temp policy -> DELETE `/api/policies/{policy_id}` -> query `/api/policies`
- Result: PASS
- Evidence:
  - delete_status: 200
  - exists_after_delete: False

### 3.6 Notification Channel Change Check
- Mail alert: disabled by design (`app/services/notifier.py` no-op for email path)
- WeCom alert: retained
- Result: PASS (behavior matches current requirement)

### 3.7 Integration Script
- Command: python tests/scripts/run_integration_tests.py
- Result: PASS

Observed outputs:
- IT-01 auth chain: PASS
- IT-02 ingest -> ids -> alerts: PASS
- IT-03 policy create/check/delete: PASS
- IT-04 device delete cleanup: PASS

### 3.8 Acceptance Script
- Command: python tests/scripts/run_acceptance_tests.py
- Result: PASS

Observed outputs:
- AT-01 service health: PASS
- AT-02 admin auth: PASS
- AT-03 TLS status check: PASS
- AT-04 lifecycle checks: PASS
- AT-05 frontend capability checks: PASS
- AT-06 notification policy check (mail disabled): PASS

### 3.9 Performance Sampling
- Command: python tests/scripts/run_performance_tests.py
- Result: PASS

Observed metrics (20 rounds):
- GET /health: avg=15.60ms, p95=17.41ms, max=25.46ms
- GET /api/devices: avg=18.50ms, p95=19.49ms, max=38.28ms
- GET /api/alerts: avg=20.12ms, p95=27.04ms, max=33.55ms

## 4. Conclusion
All covered tests in this run passed.
The current build is functionally stable for authentication, protocol handling, policy enforcement, device/policy lifecycle (create/update/delete), TLS-enabled runtime, frontend alerts auto-refresh behavior, and basic security event pipeline validation.

## 5. Known Gaps / Follow-up
1. Attack detection latency target (<=5s) is not yet measured end-to-end.
2. Raspberry Pi CPU/memory/network metrics under stress are not yet collected.
3. Delete operations are currently hard delete; no recycle bin or audit workflow yet.
4. Current performance test is sampling-based; high-concurrency benchmark is not yet included.

## 6. Recommended Next Steps
- Run attack simulation script on target test network:
  - tests/scripts/attack_simulation.sh
- Run Raspberry Pi resource monitor during stress:
  - tests/scripts/resource_monitor.sh
- Add high-concurrency benchmark tools (locust/k6) for throughput baseline.
- Add API audit logging for delete operations if compliance requires traceability.
