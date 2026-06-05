#!/usr/bin/env bash
# Cursor 浏览器 smoke：验证 health / docs / admin 可访问
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT="${CGRC_TEST_PORT:-8000}"
BASE="http://127.0.0.1:${PORT}"

if ! curl -sf "${BASE}/health" >/dev/null 2>&1; then
  "$ROOT/scripts/cursor-test-env.sh" start >/dev/null
fi

check() {
  local path="$1"
  local expect="$2"
  local body
  body="$(curl -sf "${BASE}${path}")"
  if [[ "$body" != *"$expect"* ]]; then
    echo "FAIL ${path}: expected '${expect}'" >&2
    exit 1
  fi
  echo "OK  ${path}"
}

check "/health" '"status":"ok"'
check "/admin/" 'id="root"'
check "/admin/reviews" 'id="root"'
check "/admin/appeals" 'id="root"'
check "/admin/strategies" 'id="root"'
check "/admin/wordlists" 'id="root"'

# 关键 API 路由（404 通常表示服务未重启）
api_check() {
  local label="$1"
  local url="$2"
  local code
  code="$(curl -s -o /dev/null -w "%{http_code}" -H "X-Operator-Id: platform-admin" "${BASE}${url}")"
  if [[ "$code" == "200" ]]; then
    echo "OK  ${label}"
  else
    echo "FAIL ${label} (HTTP ${code}) — run: ./scripts/cursor-test-env.sh restart" >&2
    exit 1
  fi
}

api_check "GET /v1/admin/wordlists" "/v1/admin/wordlists?app_id=app_demo"
check "/docs" 'swagger'

# 管理 API 可访问（需已 bootstrap）
if curl -sf -H "X-Operator-Id: platform-admin" "${BASE}/v1/admin/me" | grep -q platform_admin; then
  echo "OK  /v1/admin/me (platform-admin)"
else
  echo "WARN /v1/admin/me — run: ./scripts/cursor-bootstrap-data.sh" >&2
fi

echo ""
echo "Smoke passed. Open in Cursor browser:"
echo "  ${BASE}/admin"
