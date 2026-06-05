# 数据库与存储配置说明

## 设计原则

| 场景 | 存储方式 | 配置来源 |
|------|----------|----------|
| 自动化测试 | `memory` 进程内 | pytest 自动设置 |
| 本地开发 | SQLite 文件 `data/cgrc.db` | `config.yaml` |
| 预发/生产 | PostgreSQL | `config.yaml` + 环境变量 |

**程序与数据互通**：业务 API 不直接连库，统一经中台 Service → ContentStore / ORM 读写。

## 配置优先级

1. 环境变量 `CGRC_*`（最高，适合 Docker/K8s 注入密码）
2. `config.yaml`（或 `CGRC_CONFIG_FILE` 指定路径）
3. 内置默认值

### 示例：本地 SQLite

`config.yaml`：

```yaml
storage:
  backend: database
database:
  driver: sqlite
  path: data/cgrc.db
```

### 示例：生产 PostgreSQL

```yaml
storage:
  backend: database
database:
  driver: postgresql
  url: postgresql+asyncpg://user:pass@db-host:5432/cgrc
```

或使用环境变量（推荐，避免密码进文件）：

```bash
export CGRC_DATABASE__URL="postgresql+asyncpg://user:pass@db-host:5432/cgrc"
export CGRC_STORAGE__BACKEND=database
```

## 查看当前连接

```bash
curl http://localhost:8000/v1/system/storage
```

返回当前 backend、driver、目标地址（不含密码）。

## 未来：UI 配置（Phase 2）

计划路径：

1. 管理台 **系统设置 → 数据库连接**
2. 表单填写 host/port/user/password/database，点击 **测试连接**
3. 保存写入 `system_settings` 表（key=`database.connection`）
4. 可选：导出为 `config.yaml` 片段供运维归档
5. 重启或热重载后生效（热重载需额外对齐，默认先重启）

```
┌─────────────┐     保存      ┌──────────────────┐
│  Admin UI   │ ────────────▶ │ system_settings  │
└─────────────┘               └────────┬─────────┘
                                       │ 启动时合并
                              ┌────────▼─────────┐
                              │  config loader   │
                              │  yaml + env + UI │
                              └────────┬─────────┘
                                       ▼
                              PostgreSQL / SQLite
```

**Phase 1 已实现**：文件 + 环境变量配置、SQLite 持久化、`system_settings` 表结构预留。  
**Phase 2 实现**：UI 表单、连接测试 API、保存与审计。

## 测试与临时库

- `pytest` 强制 `CGRC_STORAGE__BACKEND=memory`，不写磁盘
- 集成测试数据库可用临时 SQLite：

```bash
CGRC_STORAGE__BACKEND=database \
CGRC_DATABASE__URL="sqlite+aiosqlite:////tmp/cgrc-test.db" \
pytest tests/integration/test_database_storage.py -v
```

## 数据目录

SQLite 默认路径：`data/cgrc.db`（已在 `.gitignore` 排除）
