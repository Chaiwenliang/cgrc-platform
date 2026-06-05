#!/usr/bin/env bash
# Cursor 内测试环境：启动 API + 输出可测 URL
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PORT="${CGRC_TEST_PORT:-8000}"
HOST="127.0.0.1"
BASE="http://${HOST}:${PORT}"
PID_FILE="${ROOT}/.cursor-test-server.pid"
LOG_FILE="${ROOT}/.cursor-test-server.log"

stop_server() {
  if [[ -f "$PID_FILE" ]]; then
    local pid
    pid="$(cat "$PID_FILE")"
    if kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
      echo "Stopped test server (pid $pid)"
    fi
    rm -f "$PID_FILE"
  fi
  # 清理可能占用端口的残留 uvicorn
  local orphan
  orphan="$(lsof -ti tcp:"${PORT}" 2>/dev/null || true)"
  if [[ -n "$orphan" ]]; then
    kill "$orphan" 2>/dev/null || true
  fi
}

wait_health() {
  for _ in $(seq 1 40); do
    if curl -sf "${BASE}/health" >/dev/null 2>&1; then
      return 0
    fi
    sleep 0.25
  done
  echo "Server did not become healthy in time. Log:" >&2
  tail -20 "$LOG_FILE" >&2 || true
  return 1
}

ensure_alive() {
  local pid="$1"
  sleep 1
  if ! kill -0 "$pid" 2>/dev/null; then
    echo "Server exited immediately after start. Log:" >&2
    tail -30 "$LOG_FILE" >&2 || true
    return 1
  fi
}

show_status() {
  local port_pid
  port_pid="$(lsof -ti tcp:"${PORT}" 2>/dev/null || true)"
  if [[ -n "$port_pid" ]] && curl -sf "${BASE}/health" >/dev/null 2>&1; then
    echo "running pid=${port_pid} ${BASE}"
    curl -sf "${BASE}/health" && echo ""
    return 0
  fi
  if [[ -f "$PID_FILE" ]] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    echo "running pid=$(cat "$PID_FILE") ${BASE}"
    curl -sf "${BASE}/health" && echo ""
    return 0
  fi
  echo "not running — run: ./scripts/cursor-test-env.sh start"
  return 1
}

start_server() {
  if [[ ! -f "$ROOT/cgrc/static/admin/index.html" ]]; then
    echo "Building admin UI..."
    (cd "$ROOT/admin" && npm install --silent && npm run build)
  fi

  stop_server
  source "$ROOT/.venv/bin/activate"
  : >"$LOG_FILE"
  local daemon_args=(--host "$HOST" --port "$PORT" --log "$LOG_FILE" --pid "$PID_FILE")
  if [[ "${CGRC_UVICORN_RELOAD:-0}" == "1" ]]; then
    daemon_args+=(--reload)
  fi
  "$ROOT/.venv/bin/python" "$ROOT/scripts/daemon_uvicorn.py" "${daemon_args[@]}"
  local pid
  pid="$(cat "$PID_FILE")"
  ensure_alive "$pid"
  wait_health
  if [[ "${CGRC_SKIP_BOOTSTRAP:-0}" != "1" ]]; then
    "$ROOT/scripts/cursor-bootstrap-data.sh" || true
  fi
  echo "CGRC test server ready at ${BASE}"
  echo ""
  echo "  Health:  ${BASE}/health"
  echo "  API:     ${BASE}/docs"
  echo "  Admin:   ${BASE}/admin   ← 浏览器打开后刷新即可"
  echo ""
  echo "改完代码一键验收: ./scripts/cursor-ready.sh"
  echo "Log: ${LOG_FILE}"
  echo "Stop: scripts/cursor-test-env.sh stop"
}

case "${1:-start}" in
  start) start_server ;;
  stop) stop_server ;;
  restart) stop_server; start_server ;;
  bootstrap) "$ROOT/scripts/cursor-bootstrap-data.sh" ;;
  status) show_status ;;
  *)
    echo "Usage: $0 {start|stop|restart|bootstrap|status}"
    exit 1
    ;;
esac
