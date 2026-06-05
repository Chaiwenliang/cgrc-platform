#!/usr/bin/env bash
# 为 Cursor 内置浏览器准备环境（轻量：可跳过 pytest）
# Agent 或用户：跑完后在 Cursor Browser 打开输出的 URL
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT="${CGRC_TEST_PORT:-8000}"
ADMIN_URL="http://127.0.0.1:${PORT}/admin"

export CGRC_SKIP_PYTEST="${CGRC_SKIP_PYTEST:-1}"

"$ROOT/scripts/cursor-ready.sh"

echo ""
echo "┌─────────────────────────────────────────────────────────┐"
echo "│  Cursor 内置浏览器测试                                   │"
echo "├─────────────────────────────────────────────────────────┤"
echo "│  1. 对我说：「打开管理台」→ Agent 会用 Browser 打开      │"
echo "│  2. 或 Cmd+Shift+P → Simple Browser: Show               │"
echo "│     粘贴: ${ADMIN_URL}"
echo "│  3. 账号: 平台管理员  App: app_demo  改 UI 后刷新即可   │"
echo "└─────────────────────────────────────────────────────────┘"
echo ""
echo "CURSOR_BROWSER_URL=${ADMIN_URL}"
