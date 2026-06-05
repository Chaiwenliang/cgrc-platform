# Cursor 测试环境（内置浏览器）

在 **Cursor 内置浏览器** 里验证管理台，无需切到外部 Chrome。

## 推荐流程

```bash
./scripts/cursor-ready.sh          # 改完代码：pytest + 构建 + 服务 + 数据
# 或（更快，专供浏览器点测）
./scripts/cursor-browser-test.sh   # 跳过 pytest，直接 READY
```

### 在 Cursor 里打开管理台

**方式 A — 让 Agent 打开（最省事）**

对 Agent 说：

> 打开管理台 / 在 Cursor 浏览器里测试

Agent 会执行 `cursor-ready` 并用内置 Browser 打开 `http://127.0.0.1:8000/admin`。

**方式 B — 命令面板**

1. `Cmd+Shift+P`（Mac）或 `Ctrl+Shift+P`（Win）
2. 输入 `Simple Browser: Show`
3. 地址栏粘贴：`http://127.0.0.1:8000/admin`
4. 回车

**方式 C — 一键任务（推荐）**

`Cmd+Shift+P` → `Tasks: Run Task` → **`CGRC: 一键浏览器测试`**

自动：起服务 → 注入数据 → 用 Simple Browser 打开 `http://127.0.0.1:8000/admin`

其他任务：

| 任务名 | 作用 |
|--------|------|
| `CGRC: 一键浏览器测试` | 点测全流程 + 打开浏览器 |
| `CGRC: Cursor 浏览器点测` | 起服务+数据（不自动开浏览器） |
| `CGRC: 打开管理台 URL` | 仅 Simple Browser 打开（需服务已启动） |
| `CGRC: 改完即测 (cursor-ready)` | 含 pytest 的全量验收 |

## 刷新看到最新 UI

| 改了什么 | 你要做 |
|----------|--------|
| `admin/src/**` | `./scripts/cursor-reload-ui.sh` → **Browser 标签页刷新** |
| Python API | `./scripts/cursor-test-env.sh restart`（或 `CGRC_UVICORN_RELOAD=1` 启动）后 Browser **刷新** |
| 大改 / 不确定 | `./scripts/cursor-ready.sh` → Browser **刷新** |

## 默认测试账号（自动注入）

| 下拉 | 选 |
|------|-----|
| 当前账号 | 平台管理员 (`platform-admin`) |
| 接入 App | Demo 应用 (`app_demo`) |

还可切换 `reviewer-1` 测审核员权限。

## 脚本一览

| 脚本 | 用途 |
|------|------|
| `cursor-ready.sh` | 标准改完即测（含 pytest） |
| `cursor-browser-test.sh` | 为 Cursor Browser 快速 READY（默认跳过 pytest） |
| `cursor-reload-ui.sh` | 只重建前端 |
| `cursor-test-env.sh` | 启停服务 |
| `cursor-doctor.sh` | 诊断服务/静态/API 是否就绪 |

## 打不开 /admin 或页面空白？

先跑诊断（会自动告诉你缺什么）：

```bash
./scripts/cursor-doctor.sh
```

常见原因：

| 现象 | 处理 |
|------|------|
| Connection Failed | `./scripts/cursor-test-env.sh start` |
| 一直「加载中…」 | 服务未起或 JS 404 → `cursor-doctor.sh` |
| 下拉为空 | `./scripts/cursor-bootstrap-data.sh` |

**请用带尾斜杠的地址**：http://127.0.0.1:8000/admin/

## URL

| 入口 | 地址 |
|------|------|
| **管理台** | http://127.0.0.1:8000/admin/ |
| API 文档 | http://127.0.0.1:8000/docs |
| 健康检查 | http://127.0.0.1:8000/health |

停止服务：`./scripts/cursor-test-env.sh stop`

Agent 约定：`.cursor/rules/cursor-testing.mdc`
