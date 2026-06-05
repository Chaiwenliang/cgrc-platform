#!/usr/bin/env bash
# 诊断：服务 / 静态资源 / API 是否就绪（打不开 /admin 时先跑这个）
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT="${CGRC_TEST_PORT:-8000}"
BASE="http://127.0.0.1:${PORT}"
ADMIN="${BASE}/admin/"
HDR=(-H "X-Operator-Id: platform-admin")

fail=0

check() {
  local label="$1"
  local cmd="$2"
  if eval "$cmd" >/dev/null 2>&1; then
    echo "OK   $label"
  else
    echo "FAIL $label"
    fail=1
  fi
}

check_http() {
  local label="$1"
  local url="$2"
  local expect="${3:-200}"
  local code
  code="$(curl -s -o /dev/null -w "%{http_code}" "${HDR[@]}" "$url")"
  if [[ "$code" == "$expect" ]]; then
    echo "OK   $label ($code)"
  else
    echo "FAIL $label (HTTP $code, expected $expect)"
    fail=1
  fi
}

echo "== CGRC 诊断 =="

if [[ -f "$ROOT/cgrc/static/admin/index.html" ]]; then
  echo "OK   admin build exists"
else
  echo "FAIL admin build missing — run: cd admin && npm run build"
  fail=1
fi

if lsof -ti tcp:"${PORT}" >/dev/null 2>&1; then
  echo "OK   port ${PORT} listening"
else
  echo "FAIL port ${PORT} not listening — run: ./scripts/cursor-test-env.sh start"
  fail=1
fi

check "health" "curl -sf ${BASE}/health"
check "admin html" "curl -sf ${ADMIN} | grep -q 'id=\"root\"'"

js_path="$(curl -sf "${ADMIN}" 2>/dev/null | python3 -c "import re,sys; m=re.search(r'src=\"(/admin/assets/[^\"]+\\.js)\"', sys.stdin.read()); print(m.group(1) if m else '')")"
if [[ -n "$js_path" ]]; then
  check "admin js ${js_path}" "curl -sf ${BASE}${js_path}"
else
  echo "FAIL admin js path not found in index.html"
  fail=1
fi

check_http "admin me" "${BASE}/v1/admin/me"
check_http "wordlists api" "${BASE}/v1/admin/wordlists?app_id=app_demo"
check_http "wordlist dashboard" "${BASE}/v1/dashboard/wordlists?app_id=app_demo"
check_http "strategy impact dashboard" "${BASE}/v1/dashboard/strategies?app_id=app_demo"
check_http "audit logs search" "${BASE}/v1/admin/audit-logs?app_id=app_demo&q=review"

if curl -sf -X POST -H "Content-Type: application/json" "${BASE}/v1/strategies/build-config" \
  -d '{"action":"block","keywords":["smoke"]}' | grep -q '"rules"'; then
  echo "OK   strategy build-config POST"
else
  echo "FAIL strategy build-config POST"
  fail=1
fi

review_seed_code="$(curl -s -o /dev/null -w "%{http_code}" -X POST "${HDR[@]}" "${BASE}/v1/admin/queues/seed-demo-review?app_id=app_demo")"
if [[ "$review_seed_code" == "200" || "$review_seed_code" == "403" ]]; then
  echo "OK   seed-demo-review ($review_seed_code)"
else
  echo "FAIL seed-demo-review (HTTP $review_seed_code — 若 404/405 请 restart 服务)"
  fail=1
fi

echo ""
if [[ "$fail" -eq 0 ]]; then
  echo "全部通过 → 在 Cursor 打开: ${ADMIN}"
  echo "（若仍空白，Cmd+Shift+P → Simple Browser: Show → 粘贴上述地址）"
else
  echo "有问题 → 修复后执行: ./scripts/cursor-ready.sh"
  echo "若 API 404/405：./scripts/cursor-test-env.sh restart"
  exit 1
fi
