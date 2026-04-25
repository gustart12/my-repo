#!/usr/bin/env bash
set -euo pipefail

APP_NAME="smart-home-gateway"
SERVICE_NAME="${APP_NAME}.service"
BASE_URL="${1:-http://127.0.0.1:8000}"
HEALTH_URL="${BASE_URL}/health"
DOCS_URL="${BASE_URL}/docs"
API_TLS_URL="${BASE_URL}/api/tls/status"
TMP_DIR="$(mktemp -d)"

PASS_COUNT=0
FAIL_COUNT=0

cleanup() {
  rm -rf "${TMP_DIR}" >/dev/null 2>&1 || true
}
trap cleanup EXIT

ok() {
  echo "[PASS] $*"
  PASS_COUNT=$((PASS_COUNT + 1))
}

fail() {
  echo "[FAIL] $*"
  FAIL_COUNT=$((FAIL_COUNT + 1))
}

info() {
  echo "[INFO] $*"
}

need_cmd() {
  local c="$1"
  if command -v "$c" >/dev/null 2>&1; then
    ok "command available: ${c}"
  else
    fail "command not found: ${c}"
  fi
}

http_status() {
  local url="$1"
  local out="${TMP_DIR}/http.out"
  local code
  code="$(curl -k -sS -o "${out}" -w "%{http_code}" "${url}" || true)"
  echo "${code}"
}

json_field() {
  local file="$1"
  local key="$2"
  python3 - <<'PY' "$file" "$key"
import json,sys
f,key=sys.argv[1],sys.argv[2]
try:
    with open(f,"r",encoding="utf-8") as fp:
        data=json.load(fp)
    v=data.get(key)
    print(v if v is not None else "")
except Exception:
    print("")
PY
}

info "Starting Raspberry Pi post-deployment checks..."
info "Target base URL: ${BASE_URL}"
echo

need_cmd systemctl
need_cmd curl
need_cmd python3

echo
if systemctl is-enabled "${SERVICE_NAME}" >/dev/null 2>&1; then
  ok "service enabled: ${SERVICE_NAME}"
else
  fail "service not enabled: ${SERVICE_NAME}"
fi

if systemctl is-active "${SERVICE_NAME}" >/dev/null 2>&1; then
  ok "service active: ${SERVICE_NAME}"
else
  fail "service not active: ${SERVICE_NAME}"
fi

echo
if ss -lntp 2>/dev/null | grep -q ':8000'; then
  ok "port 8000 is listening"
else
  fail "port 8000 is not listening"
fi

echo
HEALTH_CODE="$(http_status "${HEALTH_URL}")"
if [[ "${HEALTH_CODE}" == "200" ]]; then
  ok "health endpoint reachable: ${HEALTH_URL}"
else
  fail "health endpoint check failed: ${HEALTH_URL} (HTTP ${HEALTH_CODE})"
fi

DOCS_CODE="$(http_status "${DOCS_URL}")"
if [[ "${DOCS_CODE}" == "200" ]]; then
  ok "docs endpoint reachable: ${DOCS_URL}"
else
  fail "docs endpoint check failed: ${DOCS_URL} (HTTP ${DOCS_CODE})"
fi

echo
TLS_CODE="$(http_status "${API_TLS_URL}")"
if [[ "${TLS_CODE}" == "200" || "${TLS_CODE}" == "401" || "${TLS_CODE}" == "403" ]]; then
  ok "TLS status endpoint is exposed (HTTP ${TLS_CODE})"
else
  fail "TLS status endpoint check failed (HTTP ${TLS_CODE})"
fi

echo
LOG_FILE="${TMP_DIR}/service.log"
journalctl -u "${SERVICE_NAME}" -n 80 --no-pager > "${LOG_FILE}" 2>/dev/null || true
if grep -Eiq "traceback|fatal|error" "${LOG_FILE}"; then
  fail "recent logs contain error-level keywords (check journalctl output)"
else
  ok "recent logs have no obvious fatal/error keywords"
fi

if [[ -f "/opt/${APP_NAME}/.env" ]]; then
  ok "env file exists: /opt/${APP_NAME}/.env"
  if grep -q '^COAP_ENABLED=false' "/opt/${APP_NAME}/.env"; then
    ok "COAP safe default present (COAP_ENABLED=false)"
  else
    fail "COAP safe default missing (recommended: COAP_ENABLED=false)"
  fi
else
  fail "env file missing: /opt/${APP_NAME}/.env"
fi

echo
echo "========== Summary =========="
echo "PASS: ${PASS_COUNT}"
echo "FAIL: ${FAIL_COUNT}"

if [[ "${FAIL_COUNT}" -gt 0 ]]; then
  echo "Post-check completed with failures. Suggest investigating:"
  echo "  - sudo systemctl status ${SERVICE_NAME} --no-pager"
  echo "  - journalctl -u ${SERVICE_NAME} -f"
  exit 1
fi

echo "Post-check completed successfully."
