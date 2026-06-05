#!/usr/bin/env bash
# 改完代码后执行这一条：pytest + 构建 UI + 重启服务 + 注入测试数据 + smoke
# 目标：随时刷新 http://127.0.0.1:8000/admin 即可看到最新效果
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PORT="${CGRC_TEST_PORT:-8000}"
BASE="http://127.0.0.1:${PORT}"

SKIP_PYTEST="${CGRC_SKIP_PYTEST:-0}"
SKIP_BUILD="${CGRC_SKIP_BUILD:-0}"

source "$ROOT/.venv/bin/activate"

echo "========================================"
echo " CGRC cursor-ready — 改完即测"
echo "========================================"

if [[ "$SKIP_PYTEST" != "1" ]]; then
  echo ""
  echo ">> [1/5] pytest"
  python -m pytest tests/ -q --tb=line
else
  echo ""
  echo ">> [1/5] pytest (skipped, CGRC_SKIP_PYTEST=1)"
fi

if [[ "$SKIP_BUILD" != "1" ]]; then
  echo ""
  echo ">> [2/5] admin UI build"
  (cd "$ROOT/admin" && npm run build)
else
  echo ""
  echo ">> [2/5] admin build (skipped, CGRC_SKIP_BUILD=1)"
fi

echo ""
echo ">> [3/5] test server restart"
"$ROOT/scripts/cursor-test-env.sh" restart

echo ""
echo ">> [4/5] bootstrap default data"
"$ROOT/scripts/cursor-bootstrap-data.sh"

echo ""
echo ">> [5/5] HTTP smoke + 诊断"
"$ROOT/scripts/cursor-browser-smoke.sh"
"$ROOT/scripts/cursor-doctor.sh"

echo ""
echo "========================================"
echo " READY — 在 Cursor 浏览器打开并刷新："
echo "   ${BASE}/admin/"
echo ""
echo " 顶部账号选: 平台管理员 (platform-admin)"
echo " 顶部 App 选: Demo 应用 (app_demo)"
echo "========================================"
