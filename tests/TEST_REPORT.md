# Smart Home Gateway Test Plan and Midterm Evidence

## 1. Test Objective and Overall Approach

To verify correctness, stability, and deployability of the smart home security gateway, this project adopts a layered testing strategy:

1. Unit test for key algorithms and core service logic.
2. Functional test for full business workflows.
3. Integration test for cross-module collaboration.
4. Performance test for latency and load behavior.
5. Acceptance test for delivery readiness in real deployment scenarios.

The scope covers unified device authentication, protocol normalization, policy management, lightweight IDS, TLS status management, frontend alert rendering, and auto-refresh behavior.

---

## 2. Unit Test Plan (Unit Test)

### 2.1 Target
Validate logic correctness of isolated modules and guarantee expected behavior under controlled inputs.

### 2.2 Test Objects
- `app/services/auth.py`: device register, authenticate, delete.
- `app/services/protocol_adapter.py`: MQTT/CoAP/HTTP normalization.
- `app/services/ids.py`: keyword detection and traffic threshold judgment.
- `app/services/policy.py`: create, hit-check, delete.
- `app/services/security_comm.py`: TLS status reporting.

### 2.3 Key Checkpoints
- Legal device token authentication succeeds; forged token fails.
- Different protocol input yields unified output structure.
- Suspicious payload keywords trigger high-level alerts.
- Policy allow/deny is evaluated correctly by rule state.
- TLS status fields are consistent with cert/key existence.

### 2.4 Implementation
- Framework: `pytest`
- Isolated DB: `test_gateway.db`
- Case isolation: each case creates and cleans its own test data.

### 2.5 Executed Result (Evidence)
- Command: `python -m pytest -q tests/test_api.py`
- Result: **PASS**
- Detail: `8 passed`
- Covered cases:
  - `test_device_auth_success_and_failure`
  - `test_protocol_normalization_and_ids_alerts`
  - `test_policy_access_control`
  - `test_tls_status_endpoint`
  - `test_device_delete_endpoint`
  - `test_policy_delete_endpoint`
  - `test_frontend_alerts_auto_refresh_enabled`
  - `test_mail_alert_is_disabled_by_design`

---

## 3. Functional Test Plan (Functional Test)

### 3.1 Target
Verify end-to-end usability and consistency of core business operations.

### 3.2 Core Workflow Cases
- Admin login and JWT issuance.
- Device registration returning token/certificate.
- Device authentication success/failure.
- Event ingest -> protocol normalization -> IDS alert generation.
- Policy create/update/delete and access check.
- Query alerts/logs/policies/devices.
- Frontend alert auto-refresh and visibility check.

### 3.3 Expected Result
- REST status codes follow expectation (`200/401/404` etc.).
- Database state remains consistent with API/UI behavior.
- Newly generated alerts are visible on frontend in refresh cycle.
- Deleted records are no longer returned in list APIs.

### 3.4 Executed Result (Evidence)
- Command: `python tests/scripts/run_functional_tests.py`
- Result: **PASS** (run with HTTPS and valid admin credentials)
- Observed outputs:
  - `TC-01` legal auth: `HTTP 200`
  - `TC-02` illegal auth: `HTTP 401`
  - `TC-03` normalization: unified JSON with meta fields
  - `TC-04` TLS status reachable (`tls_enabled=true`)
  - `TC-06` policy deny check: `allowed=false`
  - `TC-07` device delete: `deleted=true`
  - `TC-08` policy delete: `deleted=true`

- Command: `python tests/scripts/test_alert_refresh.py --base-url https://127.0.0.1:8000`
- Result: **PASS**
- Observed outputs:
  - `backend_alert_generated=true`
  - `frontend_auto_refresh=true`

---

## 4. Integration Test Plan (Integration Test)

### 4.1 Target
Validate interface compatibility and end-to-end module collaboration.

### 4.2 Key Integration Chains
- Auth chain: login -> device register -> device auth -> protected API access.
- Detection chain: event ingest -> normalization -> IDS analyze -> event store -> alert display.
- Policy chain: policy CRUD -> access check -> result return.
- Security chain: HTTPS endpoint behavior -> TLS status endpoint check.
- Frontend-backend chain: UI action -> API call -> list/status refresh.

### 4.3 Risk and Focus
- Async startup order (MQTT/CoAP init) may affect early availability.
- Cleanup consistency after delete operations.
- Cert trust settings in HTTPS scripts (`REQUESTS_CA_BUNDLE`).

### 4.4 Executed Result (Evidence)
- Command: `python tests/scripts/run_integration_tests.py`
- Result: **PASS**
- Output summary:
  - `IT-01 auth chain`: PASS
  - `IT-02 ingest -> ids -> alerts`: PASS
  - `IT-03 policy create/check/delete`: PASS
  - `IT-04 device delete cleanup`: PASS

---

## 5. Performance Test Plan (Performance Test)

### 5.1 Target
Assess latency characteristics and basic service capacity in edge/LAN-like scenarios.

### 5.2 Metrics
- Average response time and p95/p99 latency.
- Request handling throughput trend (phase baseline).
- Alert generation visibility delay.
- CPU/memory usage on Raspberry Pi (planned).
- Long-run stability (planned 24h run).

### 5.3 Scenario
- High-frequency event ingest.
- Mixed suspicious and normal traffic.
- Concurrent policy and alert query.
- Long-run test plus resource monitor linkage.

### 5.4 Executed Result (Evidence)
- Command: `python tests/scripts/run_performance_tests.py`
- Result: **PASS**
- Latest observed metrics:
  - `GET /health`: avg `12.79ms`, p95 `31.56ms`, max `32.98ms`
  - `GET /api/devices`: avg `12.52ms`, p95 `21.08ms`, max `32.48ms`
  - `GET /api/alerts`: avg `13.05ms`, p95 `28.04ms`, max `37.24ms`

---

## 6. Acceptance Test Plan (Acceptance Test)

### 6.1 Target
Validate whether the system is deliverable for course demo and midterm review.

### 6.2 Acceptance Items
- Deploy and start successfully (local and Raspberry Pi scenario).
- Admin login and unified device auth available.
- Multi-protocol ingest and normalized processing available.
- IDS identifies typical suspicious payload and stores alerts.
- Policy CRUD and access control results are correct.
- Web UI displays devices, alerts, logs, and policies.
- HTTPS reachable and TLS status query available.
- Email alert remains disabled by design; other channels follow config.

### 6.3 Executed Result (Evidence)
- Command: `python tests/scripts/run_acceptance_tests.py`
- Result: **PASS**
- Output summary:
  - `AT-01 service health`: PASS
  - `AT-02 admin auth`: PASS
  - `AT-03 tls status`: PASS
  - `AT-04 lifecycle checks`: PASS
  - `AT-05 frontend capability checks`: PASS
  - `AT-06 notification policy check`: PASS

---

## 7. Current Gaps and Follow-up

1. End-to-end attack detection latency SLA is not fully measured.
2. Raspberry Pi stress resource data still needs formal collection.
3. Current performance baseline is sampling-based, not full high-concurrency stress.
4. Shell-based scripts require Linux/WSL runtime and are not directly portable on pure Windows hosts.

---

## 8. Conclusion

The current test implementation aligns with the layered strategy (unit, functional, integration, performance, acceptance) and has provided reproducible evidence that core capabilities are functioning as expected. Existing gaps are primarily in stress-depth and edge deployment observability, which can be addressed in the next iteration through attack simulation, resource monitoring, and high-concurrency benchmarking.
