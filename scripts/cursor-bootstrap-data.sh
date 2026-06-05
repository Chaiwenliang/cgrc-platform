#!/usr/bin/env bash
# 为本地管理台注入默认可测数据（无用户/App 时自动执行，可重复执行）
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT="${CGRC_TEST_PORT:-8000}"
BASE="http://127.0.0.1:${PORT}"

json_len() {
  python3 -c "import sys,json; d=json.load(sys.stdin); print(len(d.get('$1',[])))" 2>/dev/null || echo 0
}

curl_quiet() {
  curl -sf "$@" 2>/dev/null || true
}

http_code() {
  curl -s -o /dev/null -w "%{http_code}" "$@"
}

echo "== Bootstrap test data (${BASE}) =="

if ! curl -sf "${BASE}/health" >/dev/null; then
  echo "Server not running. Run: ./scripts/cursor-test-env.sh start" >&2
  exit 1
fi

# 检测服务是否为最新代码（旧进程会导致新 API 404）
wl_status="$(http_code -H "X-Operator-Id: platform-admin" "${BASE}/v1/admin/wordlists?app_id=app_demo")"
if [[ "$wl_status" == "404" ]]; then
  echo "ERROR: /v1/admin/wordlists 返回 404 — 服务可能是旧代码。" >&2
  echo "请执行: ./scripts/cursor-test-env.sh restart" >&2
  exit 1
fi

users="$(curl_quiet "${BASE}/v1/admin/reviewers" | json_len items)"
if [[ "$users" == "0" ]]; then
  echo "  + platform-admin (平台管理员)"
  curl_quiet -X POST "${BASE}/v1/admin/reviewers/batch" \
    -H "Content-Type: application/json" \
    -d '{"items":[{"reviewer_id":"platform-admin","display_name":"平台管理员","role":"platform_admin","app_ids":[]}],"replace_existing":false}'
else
  echo "  · users already present ($users)"
fi

HDR=(-H "X-Operator-Id: platform-admin")
apps="$(curl_quiet "${BASE}/v1/admin/apps" "${HDR[@]}" | json_len items)"
if [[ "$apps" == "0" ]]; then
  echo "  + app_demo (Demo 应用)"
  curl_quiet -X POST "${BASE}/v1/admin/apps" \
    "${HDR[@]}" -H "Content-Type: application/json" \
    -d '{"app_key":"app_demo","display_name":"Demo 应用","description":"Cursor 默认可测 App","products":[{"product_key":"feed","display_name":"信息流","scenes":["post","comment"],"enabled":true}]}' \
    >/dev/null
else
  echo "  · apps already present ($apps)"
fi

if ! curl_quiet "${BASE}/v1/admin/reviewers" "${HDR[@]}" | python3 -c "import sys,json; ids={i['reviewer_id'] for i in json.load(sys.stdin).get('items',[])}; raise SystemExit(0 if 'reviewer-1' in ids else 1)"; then
  echo "  + reviewer-1 (审核员)"
  curl_quiet -X POST "${BASE}/v1/admin/reviewers/batch" \
    "${HDR[@]}" -H "Content-Type: application/json" \
    -d '{"items":[{"reviewer_id":"reviewer-1","display_name":"审核员甲","role":"reviewer","app_ids":["app_demo"]}],"replace_existing":false}'
else
  echo "  · reviewer-1 already present"
fi

curl_quiet -X POST "${BASE}/v1/admin/queues/seed-demo-review?app_id=app_demo" "${HDR[@]}" >/dev/null && echo "  · demo review queues seeded" || echo "  · demo review queues skip"
curl_quiet -X POST "${BASE}/v1/admin/demo/seed-comment-review-case?app_id=app_demo" "${HDR[@]}" >/dev/null && echo "  · demo comment review case seeded" || echo "  · demo comment review case skip"
curl_quiet -X POST "${BASE}/v1/admin/wordlists/seed-demo?app_id=app_demo" "${HDR[@]}" >/dev/null && echo "  · demo wordlists seeded" || echo "  · demo wordlists skip"
std_code="$(http_code -X POST "${BASE}/v1/admin/standards/seed-demo?app_id=app_demo&repair=true" "${HDR[@]}")"
if [[ "$std_code" == "200" ]]; then
  echo "  · demo governance standards seeded"
elif [[ "$std_code" == "500" ]]; then
  echo "  ! standards seed failed (HTTP 500) — 请执行: ./scripts/cursor-test-env.sh restart" >&2
else
  echo "  · demo standards skip (HTTP ${std_code})"
fi
curl_quiet -X POST "${BASE}/v1/admin/strategies/seed-demo?app_id=app_demo" "${HDR[@]}" >/dev/null && echo "  · demo strategies seeded" || echo "  · demo strategies skip"

echo ""
echo "Default operator: platform-admin"
echo "Default app:      app_demo"
echo "Reviewer account: reviewer-1"
