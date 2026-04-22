#!/usr/bin/env bash
set -euo pipefail

APP_USER="tgstt"
INSTALL_DIR="/opt/tg-stt-bot"
SERVICE_NAME="tg-stt-bot.service"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3.11}"

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run this installer as root"
  exit 1
fi

if ! command -v "${PYTHON_BIN}" >/dev/null 2>&1; then
  PYTHON_BIN="python3"
fi

"${PYTHON_BIN}" - <<'PY'
import sys
if sys.version_info < (3, 11):
    raise SystemExit("Python 3.11+ is required")
PY

if ! id -u "${APP_USER}" >/dev/null 2>&1; then
  useradd --system --home "${INSTALL_DIR}" --shell /usr/sbin/nologin "${APP_USER}"
fi

install -d -o "${APP_USER}" -g "${APP_USER}" "${INSTALL_DIR}"
install -d -o "${APP_USER}" -g "${APP_USER}" "${INSTALL_DIR}/data" "${INSTALL_DIR}/tmp"

rm -rf "${INSTALL_DIR}/app" "${INSTALL_DIR}/deploy" "${INSTALL_DIR}/tests"
cp -a "${PROJECT_ROOT}/app" "${INSTALL_DIR}/app"
cp -a "${PROJECT_ROOT}/deploy" "${INSTALL_DIR}/deploy"
cp -a "${PROJECT_ROOT}/tests" "${INSTALL_DIR}/tests"
cp "${PROJECT_ROOT}/requirements.txt" "${INSTALL_DIR}/requirements.txt"
cp "${PROJECT_ROOT}/README.md" "${INSTALL_DIR}/README.md"
cp "${PROJECT_ROOT}/.env.example" "${INSTALL_DIR}/.env.example"

if [[ ! -f "${INSTALL_DIR}/.env" ]]; then
  cp "${INSTALL_DIR}/.env.example" "${INSTALL_DIR}/.env"
fi

if [[ -n "${BOT_TOKEN:-}" ]]; then
  sed -i "s|^BOT_TOKEN=.*|BOT_TOKEN=${BOT_TOKEN}|" "${INSTALL_DIR}/.env"
fi

"${PYTHON_BIN}" -m venv "${INSTALL_DIR}/.venv"
"${INSTALL_DIR}/.venv/bin/pip" install --upgrade pip setuptools wheel
"${INSTALL_DIR}/.venv/bin/pip" install -r "${INSTALL_DIR}/requirements.txt"

chown -R "${APP_USER}:${APP_USER}" "${INSTALL_DIR}"
cp "${INSTALL_DIR}/deploy/${SERVICE_NAME}" "/etc/systemd/system/${SERVICE_NAME}"
systemctl daemon-reload
systemctl enable "${SERVICE_NAME}"

if ! grep -Eq '^BOT_TOKEN=.+$' "${INSTALL_DIR}/.env"; then
  echo "Set BOT_TOKEN in ${INSTALL_DIR}/.env or run with BOT_TOKEN=... before starting the service"
  exit 1
fi

systemctl restart "${SERVICE_NAME}"
systemctl status "${SERVICE_NAME}" --no-pager
