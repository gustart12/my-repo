#!/usr/bin/env bash
set -euo pipefail

APP_NAME="smart-home-gateway"
INSTALL_DIR="/opt/${APP_NAME}"
VENV_DIR="${INSTALL_DIR}/.venv"
SERVICE_FILE="/etc/systemd/system/${APP_NAME}.service"
APP_USER="${SUDO_USER:-}"

if [[ "${EUID}" -ne 0 ]]; then
  echo "Please run with sudo: sudo ./scripts/install_rpi.sh"
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [[ -z "${APP_USER}" ]]; then
  if id -u pi >/dev/null 2>&1; then
    APP_USER="pi"
  else
    APP_USER="root"
  fi
fi

echo "[1/8] Installing OS dependencies..."
apt-get update
apt-get install -y python3 python3-venv python3-pip iptables ca-certificates rsync

echo "[2/8] Preparing install directory: ${INSTALL_DIR}"
mkdir -p "${INSTALL_DIR}"

echo "[3/8] Copying project files..."
if command -v rsync >/dev/null 2>&1; then
  rsync -a --delete --exclude ".venv" --exclude "__pycache__" "${PROJECT_ROOT}/" "${INSTALL_DIR}/"
else
  cp -a "${PROJECT_ROOT}/." "${INSTALL_DIR}/"
fi

echo "[4/8] Creating Python virtual environment..."
python3 -m venv "${VENV_DIR}"
"${VENV_DIR}/bin/pip" install --upgrade pip wheel

echo "[5/8] Installing Python dependencies..."
if ! "${VENV_DIR}/bin/pip" install -r "${INSTALL_DIR}/requirements.txt"; then
  echo "requirements install failed, applying fallback set without optional packages..."
  "${VENV_DIR}/bin/pip" install fastapi uvicorn sqlalchemy pydantic-settings python-multipart PyJWT cryptography paho-mqtt requests
fi

echo "[6/8] Preparing runtime configuration..."
if [[ ! -f "${INSTALL_DIR}/.env" ]]; then
  cp "${INSTALL_DIR}/.env.example" "${INSTALL_DIR}/.env"
fi

# Safe defaults for Raspberry Pi deployment.
if grep -q '^COAP_ENABLED=' "${INSTALL_DIR}/.env"; then
  sed -i 's/^COAP_ENABLED=.*/COAP_ENABLED=false/' "${INSTALL_DIR}/.env"
else
  echo "COAP_ENABLED=false" >> "${INSTALL_DIR}/.env"
fi

if grep -q '^SMTP_ENABLED=' "${INSTALL_DIR}/.env"; then
  sed -i 's/^SMTP_ENABLED=.*/SMTP_ENABLED=false/' "${INSTALL_DIR}/.env"
else
  echo "SMTP_ENABLED=false" >> "${INSTALL_DIR}/.env"
fi

echo "[7/8] Installing systemd service..."
cat > "${SERVICE_FILE}" <<EOF
[Unit]
Description=Smart Home Security Gateway
After=network.target

[Service]
Type=simple
WorkingDirectory=${INSTALL_DIR}
EnvironmentFile=${INSTALL_DIR}/.env
ExecStart=${VENV_DIR}/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=3
User=${APP_USER}

[Install]
WantedBy=multi-user.target
EOF

chown -R "${APP_USER}:${APP_USER}" "${INSTALL_DIR}"
systemctl daemon-reload
systemctl enable "${APP_NAME}.service"

echo "[8/8] Starting service..."
systemctl restart "${APP_NAME}.service"
sleep 1
systemctl status "${APP_NAME}.service" --no-pager || true

IP_ADDR="$(hostname -I 2>/dev/null | awk '{print $1}')"
echo
echo "Deployment completed."
echo "Open API docs: http://${IP_ADDR:-<raspberry-pi-ip>}:8000/docs"
echo "Service logs: journalctl -u ${APP_NAME}.service -f"
