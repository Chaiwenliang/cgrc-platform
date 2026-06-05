#!/usr/bin/env bash
# 仅改 admin 前端时：构建 + 确保服务在跑 + 提示刷新
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT="${CGRC_TEST_PORT:-8000}"
BASE="http://127.0.0.1:${PORT}"

cd "$ROOT/admin"
npm run build

if ! curl -sf "${BASE}/health" >/dev/null 2>&1; then
  echo ""
  echo "服务未运行，正在启动..."
  "$ROOT/scripts/cursor-test-env.sh" start
else
  echo ""
  echo "服务已在运行 (${BASE})"
  "$ROOT/scripts/cursor-bootstrap-data.sh" || true
fi

echo ""
echo "UI 已更新 → 刷新 ${BASE}/admin"
echo "全量验收（含 pytest）→ ./scripts/cursor-ready.sh"
