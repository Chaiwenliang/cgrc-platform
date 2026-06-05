# CGRC — 内容与用户统一治理风控中台

## 文档

- [PRD](docs/PRD-v1.0.md) | [技术设计](docs/TECH-DESIGN.md) | [测试计划](docs/TEST-PLAN.md) | [决策记录](docs/DECISIONS.md)

## 快速开始

```bash
cd "/Users/elan/Desktop/内容治理策略中台"
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest tests/ -v --cov=cgrc
uvicorn cgrc.main:app --reload
# 管理台：http://127.0.0.1:8000/admin （修改 admin/ 后需 npm run build）
cd admin && npm install && npm run build
```

## 测试（Cursor 内完成 · 改完即测）

改完代码后执行一条命令，即可刷新管理台验证效果：

```bash
./scripts/cursor-ready.sh
# → pytest + 构建 admin + 重启服务 + 注入测试数据 + smoke
# → 在 Cursor 内置浏览器打开 http://127.0.0.1:8000/admin 并刷新
./scripts/cursor-browser-test.sh   # 专供 Cursor Browser 快速就绪
```

| 脚本 | 用途 |
|------|------|
| `cursor-ready.sh` | 标准验收（含 pytest） |
| `cursor-browser-test.sh` | Cursor 内置浏览器点测（默认跳过 pytest） |
| `cursor-reload-ui.sh` | 只改了 `admin/src/**` |

**Cursor 内置浏览器**：`Cmd+Shift+P` → `Tasks: Run Task` → **`CGRC: 一键浏览器测试`**  
或 `Simple Browser: Show` → `http://127.0.0.1:8000/admin`；也可对 Agent 说「打开管理台」。

默认账号：`platform-admin` · 默认 App：`app_demo` · 详见 [CURSOR-TEST-ENV.md](docs/CURSOR-TEST-ENV.md)

约定见 `.cursor/rules/cursor-testing.mdc`（Agent 每次改完必须跑 `cursor-ready`）。

## 开发原则

1. 不确定必对齐（`docs/DECISIONS.md`）
2. 功能必带测试（`docs/TEST-PLAN.md`）
