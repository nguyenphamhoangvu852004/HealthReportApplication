#!/usr/bin/env bash
set -Eeuo pipefail

REPO_URL="https://github.com/nguyenphamhoangvu852004/HealthReportApplication.git"
ACTION="${1:-start}"
if [[ $# -gt 0 ]]; then shift; fi
if [[ $# -gt 0 ]]; then
  echo "Error: unexpected arguments: $*" >&2
  exit 2
fi

usage() {
  cat <<'HELP'
Health Report launcher

Usage: ./run.sh [OPTION]

Options:
  --start       Install dependencies if needed and launch the app (default)
  --stop        Stop services started by this launcher
  --uninstall   Stop services and delete the entire HealthReportApplication folder
  --help        Show this help
HELP
}

case "$ACTION" in
  start|--start|--stop|--uninstall|--help|-h) ;;
  *) echo "Error: unknown option '$ACTION'. Use --help." >&2; exit 2 ;;
esac
if [[ "$ACTION" == "--help" || "$ACTION" == "-h" ]]; then
  usage
  exit 0
fi

APP_DIR="${HEALTHREPORT_APP_DIR:-}"
SCRIPT_SOURCE="${BASH_SOURCE[0]:-}"
if [[ -z "$APP_DIR" && -n "$SCRIPT_SOURCE" && -f "$SCRIPT_SOURCE" ]]; then
  SCRIPT_DIR="$(cd "$(dirname "$SCRIPT_SOURCE")" && pwd)"
  if [[ -f "$SCRIPT_DIR/backend/main.py" ]]; then APP_DIR="$SCRIPT_DIR"; fi
fi
if [[ -z "$APP_DIR" ]]; then APP_DIR="$PWD/HealthReportApplication"; fi

if [[ ! -f "$APP_DIR/backend/main.py" ]]; then
  if [[ "$ACTION" == "--stop" || "$ACTION" == "--uninstall" ]]; then
    echo "No Health Report installation found at $APP_DIR. Nothing to do."
    exit 0
  fi
  if [[ -e "$APP_DIR" ]]; then
    echo "Error: $APP_DIR exists but is not a HealthReportApplication checkout." >&2
    echo "Set HEALTHREPORT_APP_DIR to a different directory and rerun." >&2
    exit 1
  fi
  if ! command -v git >/dev/null 2>&1; then
    echo "Error: Git is required to clone the repository." >&2
    exit 1
  fi
  echo "Cloning HealthReportApplication into $APP_DIR ..."
  git clone --depth 1 "$REPO_URL" "$APP_DIR"
fi
APP_DIR="$(cd "$APP_DIR" && pwd -P)"

RUNTIME_DIR="$APP_DIR/.run"
BACKEND_PID_FILE="$RUNTIME_DIR/backend.pid"
FRONTEND_PID_FILE="$RUNTIME_DIR/frontend.pid"
FRONTEND_PORT_FILE="$RUNTIME_DIR/frontend.port"
LOG_DIR="$RUNTIME_DIR/logs"
BACKEND_LOG="$LOG_DIR/backend.log"
FRONTEND_LOG="$LOG_DIR/frontend.log"

process_matches() {
  local pid="$1" signature="$2" command_line
  [[ "$pid" =~ ^[0-9]+$ ]] || return 1
  kill -0 "$pid" 2>/dev/null || return 1
  command_line="$(ps -p "$pid" -o command= 2>/dev/null || true)"
  [[ "$command_line" == *"$signature"* ]]
}

stop_process_file() {
  local pid_file="$1" signature="$2" label="$3" pid
  [[ -f "$pid_file" ]] || return 0
  pid="$(cat "$pid_file" 2>/dev/null || true)"
  if process_matches "$pid" "$signature"; then
    echo "Stopping $label (PID $pid)..."
    kill "$pid" 2>/dev/null || true
    for _ in {1..30}; do
      kill -0 "$pid" 2>/dev/null || break
      sleep 0.1
    done
    if kill -0 "$pid" 2>/dev/null; then kill -KILL "$pid" 2>/dev/null || true; fi
  elif [[ -n "$pid" ]]; then
    echo "Removing stale $label PID file."
  fi
  rm -f "$pid_file"
}

stop_services() {
  stop_process_file "$BACKEND_PID_FILE" "uvicorn main:app" "backend"
  stop_process_file "$FRONTEND_PID_FILE" "http.server" "frontend"
  rm -f "$FRONTEND_PORT_FILE"
}

open_frontend() {
  local url="$1"
  if [[ "${HEALTHREPORT_NO_BROWSER:-0}" == "1" ]]; then return; fi
  if command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$url" >/dev/null 2>&1 || true
  elif command -v open >/dev/null 2>&1; then
    open "$url" >/dev/null 2>&1 || true
  elif command -v cmd.exe >/dev/null 2>&1; then
    cmd.exe /c start "" "$url" >/dev/null 2>&1 || true
  fi
}

if [[ "$ACTION" == "--stop" ]]; then
  stop_services
  echo "Health Report stopped."
  exit 0
fi
if [[ "$ACTION" == "--uninstall" ]]; then
  if [[ "$APP_DIR" == "/" || "$APP_DIR" == "${HOME:-}" || \
        ( ! -d "$APP_DIR/.git" && ! -f "$APP_DIR/.git" ) ]]; then
    echo "Error: refusing to uninstall unsafe or non-repository path: $APP_DIR" >&2
    exit 1
  fi
  stop_services
  APP_PARENT="$(dirname "$APP_DIR")"
  APP_NAME="$(basename "$APP_DIR")"
  echo "Deleting the complete project folder: $APP_DIR"
  cd "$APP_PARENT"
  rm -rf -- "$APP_NAME"
  echo "Health Report has been uninstalled."
  exit 0
fi

# Repeated starts reuse the running app instead of selecting another port.
if [[ -f "$BACKEND_PID_FILE" && -f "$FRONTEND_PID_FILE" ]]; then
  BACKEND_EXISTING_PID="$(cat "$BACKEND_PID_FILE" 2>/dev/null || true)"
  FRONTEND_EXISTING_PID="$(cat "$FRONTEND_PID_FILE" 2>/dev/null || true)"
  if process_matches "$BACKEND_EXISTING_PID" "uvicorn main:app" \
    && process_matches "$FRONTEND_EXISTING_PID" "http.server"; then
    FRONTEND_PORT="$(cat "$FRONTEND_PORT_FILE" 2>/dev/null || echo 5500)"
    FRONTEND_URL="http://127.0.0.1:$FRONTEND_PORT/index.html"
    echo "Health Report is already running:"
    echo "  Frontend: $FRONTEND_URL"
    echo "  Backend:  http://127.0.0.1:8000"
    echo "  API docs: http://127.0.0.1:8000/docs"
    open_frontend "$FRONTEND_URL"
    exit 0
  fi
  stop_services
fi

if ! command -v git >/dev/null 2>&1; then
  echo "Error: Git is required." >&2
  exit 1
fi
if command -v python3 >/dev/null 2>&1; then
  BASE_PYTHON="$(command -v python3)"
elif command -v python >/dev/null 2>&1; then
  BASE_PYTHON="$(command -v python)"
else
  echo "Error: Python 3 is required. Install Python 3, then rerun this command." >&2
  exit 1
fi

VENV="$APP_DIR/backend/.venv"
FRONTEND_DIR="$APP_DIR/frontend"
if [[ ! -f "$FRONTEND_DIR/index.html" ]]; then
  echo "Error: frontend entry point is missing: $FRONTEND_DIR/index.html" >&2
  exit 1
fi
if [[ ! -x "$VENV/bin/python" && ! -x "$VENV/Scripts/python.exe" ]]; then
  echo "Creating Python virtual environment..."
  "$BASE_PYTHON" -m venv "$VENV"
fi
if [[ -x "$VENV/bin/python" ]]; then
  VENV_PYTHON="$VENV/bin/python"
elif [[ -x "$VENV/Scripts/python.exe" ]]; then
  VENV_PYTHON="$VENV/Scripts/python.exe"
else
  echo "Error: could not find the virtual environment Python executable." >&2
  exit 1
fi

echo "Installing backend dependencies..."
"$VENV_PYTHON" -m pip install -r "$APP_DIR/backend/requirements.txt"

if [[ -n "${HEALTHREPORT_FRONTEND_PORT:-}" ]]; then
  FRONTEND_PORT="$HEALTHREPORT_FRONTEND_PORT"
else
  FRONTEND_PORT="$("$VENV_PYTHON" - <<'PY'
import socket

for port in range(5500, 5511):
    try:
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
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
mkdir -p "$LOG_DIR"

CLEANED_UP=0
cleanup() {
  if [[ "$CLEANED_UP" == "1" ]]; then return; fi
  CLEANED_UP=1
  echo
  echo "Stopping Health Report services..."
  kill "${BACKEND_PID:-}" "${FRONTEND_PID:-}" 2>/dev/null || true
  wait "${BACKEND_PID:-}" "${FRONTEND_PID:-}" 2>/dev/null || true
  rm -f "$BACKEND_PID_FILE" "$FRONTEND_PID_FILE" "$FRONTEND_PORT_FILE"
}
trap cleanup INT TERM EXIT

(
  cd "$APP_DIR/backend"
  exec "$VENV_PYTHON" -m uvicorn main:app --host 127.0.0.1 --port 8000
) >"$BACKEND_LOG" 2>&1 &
BACKEND_PID=$!
printf '%s\n' "$BACKEND_PID" >"$BACKEND_PID_FILE"

(
  cd "$FRONTEND_DIR"
  exec python3 -m http.server "$FRONTEND_PORT" --bind 127.0.0.1
) >"$FRONTEND_LOG" 2>&1 &
FRONTEND_PID=$!
printf '%s\n' "$FRONTEND_PID" >"$FRONTEND_PID_FILE"
printf '%s\n' "$FRONTEND_PORT" >"$FRONTEND_PORT_FILE"

if ! "$VENV_PYTHON" - <<'PY'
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
  exit 1
fi

if ! "$VENV_PYTHON" - <<'PY'
import os
import time
import urllib.error
import urllib.request

frontend_port = os.environ["HEALTHREPORT_FRONTEND_PORT"]
for _ in range(20):
    try:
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
  echo "Error: frontend index.html did not start. See $FRONTEND_LOG" >&2
  exit 1
fi

if ! process_matches "$BACKEND_PID" "uvicorn main:app" || ! process_matches "$FRONTEND_PID" "http.server"; then
  echo "Error: a service exited during startup. Check logs in $LOG_DIR" >&2
  exit 1
fi

FRONTEND_URL="http://127.0.0.1:$FRONTEND_PORT/index.html"
echo "Health Report is running:"
echo "  Frontend: $FRONTEND_URL"
echo "  Backend:  http://127.0.0.1:8000"
echo "  API docs: http://127.0.0.1:8000/docs"
echo "Use './run.sh --stop' to stop the services or Ctrl+C in this terminal."
open_frontend "$FRONTEND_URL"
wait "$BACKEND_PID" "$FRONTEND_PID"
