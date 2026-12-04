#!/usr/bin/env bash
set -Eeuo pipefail

REPO_URL="https://github.com/nguyenphamhoangvu852004/HealthReportApplication.git"
APP_DIR="${HEALTHREPORT_APP_DIR:-}"

if ! command -v git >/dev/null 2>&1; then
  echo "Error: Git is required to clone the repository." >&2
  exit 1
fi

# Running from a checkout reuses it. Piping this script from GitHub clones the repo.
SCRIPT_SOURCE="${BASH_SOURCE[0]:-}"
if [[ -z "$APP_DIR" && -f "$SCRIPT_SOURCE" ]]; then
  SCRIPT_DIR="$(cd "$(dirname "$SCRIPT_SOURCE")" && pwd)"
  if [[ -f "$SCRIPT_DIR/backend/main.py" ]]; then
    APP_DIR="$SCRIPT_DIR"
  fi
fi

if [[ -z "$APP_DIR" ]]; then
  APP_DIR="$PWD/HealthReportApplication"
fi

if [[ ! -f "$APP_DIR/backend/main.py" ]]; then
  if [[ -e "$APP_DIR" ]]; then
    echo "Error: $APP_DIR exists but is not a HealthReportApplication checkout." >&2
    echo "Set HEALTHREPORT_APP_DIR to a different directory and rerun." >&2
    exit 1
  fi
  echo "Cloning HealthReportApplication into $APP_DIR ..."
  git clone --depth 1 "$REPO_URL" "$APP_DIR"
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: Python 3 is required. Install Python 3, then rerun this command." >&2
  exit 1
fi
VENV="$APP_DIR/backend/.venv"
FRONTEND_DIR="$APP_DIR/frontend"
if [[ ! -f "$FRONTEND_DIR/index.html" ]]; then
  echo "Error: frontend entry point is missing: $FRONTEND_DIR/index.html" >&2
  exit 1
fi

if [[ ! -x "$VENV/bin/python" ]]; then
  echo "Creating Python virtual environment..."
  python3 -m venv "$VENV"
fi

echo "Installing backend dependencies..."
"$VENV/bin/python" -m pip install -r "$APP_DIR/backend/requirements.txt"

if [[ -n "${HEALTHREPORT_FRONTEND_PORT:-}" ]]; then
  FRONTEND_PORT="$HEALTHREPORT_FRONTEND_PORT"
else
  FRONTEND_PORT="$("$VENV/bin/python" - <<'PY'
import socket

for port in range(5500, 5511):
    try:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", port))
        print(port)
        break
    except OSError:
        continue
else:
    raise SystemExit("No free frontend port found in 5500-5510")
PY
)"
fi
export HEALTHREPORT_FRONTEND_PORT="$FRONTEND_PORT"

LOG_DIR="${TMPDIR:-/tmp}/healthreport-application"
mkdir -p "$LOG_DIR"
BACKEND_LOG="$LOG_DIR/backend.log"
FRONTEND_LOG="$LOG_DIR/frontend.log"

cleanup() {
  if [[ "${CLEANED_UP:-0}" == "1" ]]; then return; fi
  CLEANED_UP=1
  echo
  echo "Stopping Health Report services..."
  kill "${BACKEND_PID:-}" "${FRONTEND_PID:-}" 2>/dev/null || true
  wait "${BACKEND_PID:-}" "${FRONTEND_PID:-}" 2>/dev/null || true
}
trap cleanup INT TERM EXIT

(
  cd "$APP_DIR/backend"
  exec "$VENV/bin/uvicorn" main:app --host 127.0.0.1 --port 8000
) >"$BACKEND_LOG" 2>&1 &
BACKEND_PID=$!

(
  cd "$FRONTEND_DIR"
  exec python3 -m http.server "$FRONTEND_PORT" --bind 127.0.0.1
) >"$FRONTEND_LOG" 2>&1 &
FRONTEND_PID=$!

if ! "$VENV/bin/python" - <<'PY'
import time
import urllib.error
import urllib.request

for _ in range(40):
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/", timeout=1) as response:
            if response.status == 200:
                break
    except (urllib.error.URLError, TimeoutError):
        time.sleep(0.5)
else:
    raise SystemExit(1)
PY
then
  echo "Error: backend did not start. See $BACKEND_LOG" >&2
  cleanup
  exit 1
fi

if ! "$VENV/bin/python" - <<'PY'
import time
import os
import urllib.error
import urllib.request

for _ in range(20):
    try:
        frontend_port = os.environ["HEALTHREPORT_FRONTEND_PORT"]
        with urllib.request.urlopen(f"http://127.0.0.1:{frontend_port}/index.html", timeout=1) as response:
            page = response.read(4096).decode("utf-8", errors="replace")
            if response.status == 200 and "<title>Báo cáo sức khỏe</title>" in page:
                break
    except (urllib.error.URLError, TimeoutError):
        time.sleep(0.25)
else:
    raise SystemExit(1)
PY
then
  echo "Error: frontend did not start. See $FRONTEND_LOG" >&2
  cleanup
  exit 1
fi

echo "Health Report is running:"
FRONTEND_URL="http://127.0.0.1:$FRONTEND_PORT/index.html"
echo "  Frontend: $FRONTEND_URL"
echo "  Backend:  http://127.0.0.1:8000"
echo "  API docs: http://127.0.0.1:8000/docs"
echo "Press Ctrl+C to stop both services."

if [[ "${HEALTHREPORT_NO_BROWSER:-0}" != "1" ]]; then
  if command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$FRONTEND_URL" >/dev/null 2>&1 || true
  elif command -v open >/dev/null 2>&1; then
    open "$FRONTEND_URL" >/dev/null 2>&1 || true
  fi
fi

wait "$BACKEND_PID" "$FRONTEND_PID"
