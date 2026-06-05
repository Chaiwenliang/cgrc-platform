# 能力开发清单（逐项验收）

> **原则**：一次只做一个能力 → 开发 → 测试全绿 → 你确认 → 再开下一个。  
> 不确定项先对齐，记录于 `docs/DECISIONS.md`。

## 状态说明

| 标记 | 含义 |
|------|------|
| ✅ | 已完成并通过测试 |
| 🚧 | 进行中 |
| ⏳ | 未开始 |
| 🔗 | 依赖前置能力 |

---

## CAP-01 内容接入与初始可见性 ✅

**范围**：业务提交内容，中台受理并落库，返回初始双视图状态；支持查询。

| 交付项 | 状态 |
|--------|------|
| `POST /v1/content/submit` | ✅ |
| `POST /v1/content/resubmit` | ✅ |
| `GET /v1/content/{id}/visibility` | ✅ |
| `POST /v1/content/batch-visibility` | ✅ |
| 幂等 | ✅ |
| 持久化 SQLite / memory | ✅ |
| trace_id + version | ✅ |

**不在本能力范围**：机审、人审、处罚拦截、Webhook、曝光变更

**验收测试**：`tests/capabilities/test_cap01_content_ingest.py` — 10 cases

---

## CAP-02 存储与配置 ✅

config.yaml、环境变量、SQLite 持久化、`GET /v1/system/storage`

**验收测试**：`tests/capabilities/test_cap02_storage.py` + `tests/integration/test_database_storage.py`

---

## CAP-03 异步治理流水线 ✅

submit/resubmit 后立即返回；后台异步执行治理；`governance_status`: pending → processing → completed

**不在本能力范围**：规则命中、可见性变更（CAP-04）

**验收测试**：`tests/capabilities/test_cap03_async_governance.py`

---

## CAP-04 规则引擎与机审决策 ✅

关键词/规则匹配 → pass / block / review，更新可见性与 `governance_decision`

**验收**：`tests/capabilities/test_cap04_policy_engine.py`

---

## CAP-05 用户限制与处罚 ✅

restrictions 持久化、submit/resubmit 前拦截、处罚下发与撤销 API

**验收**：`tests/capabilities/test_cap05_restrictions.py`

---

## CAP-06 用户标签与策略路由 ✅

用户打标 → 策略包路由（default / strict）；新用户无标签走 default；high_risk 走 strict 全量送人审

**验收**：`tests/capabilities/test_cap06_tag_routing.py`

---

## CAP-07 曝光 tier / weight ✅

治理完成后输出初始 `exposure_tier` + `exposure_weight`；业务上报互动指标驱动升/降层。

| 交付项 | 状态 |
|--------|------|
| 治理后初始曝光（pass→L1_cold，block/review→L0_zero） | ✅ |
| `GET /v1/content/{id}/exposure` | ✅ |
| `POST /v1/content/batch-exposure` | ✅ |
| visibility / batch-visibility 含 exposure 字段 | ✅ |
| `POST /v1/metrics/report`（likes 升层、reports 降层） | ✅ |

**验收**：`tests/capabilities/test_cap07_exposure.py`

---

## CAP-08 注册风控 ✅

业务注册前同步 check、注册成功后 notify；支持 blocklist 与 IP 频率限制。

| 交付项 | 状态 |
|--------|------|
| `POST /v1/register/check`（allow / block / challenge） | ✅ |
| `POST /v1/register/notify`（记录事件 + 可选打标） | ✅ |
| `POST /v1/register/blocklist`（IP / phone_hash / device_id） | ✅ |
| IP 24h 频率：≥3 challenge、≥5 block | ✅ |
| challenge 打标 `reg_medium_risk`（不自动走 strict） | ✅ |

**验收**：`tests/capabilities/test_cap08_registration.py`

---

## CAP-09 人工审核（独立队列） ✅

机审 `review` 决策自动入独立人审队列；审核员认领、裁定后更新内容可见性与曝光。

| 交付项 | 状态 |
|--------|------|
| 机审 review → 自动创建人审任务 | ✅ |
| `GET /v1/reviews`（按 app/status 筛选） | ✅ |
| `GET /v1/reviews/{id}` | ✅ |
| `POST /v1/reviews/{id}/claim` | ✅ |
| `POST /v1/reviews/{id}/decide`（approve/reject） | ✅ |
| 裁定后更新 governance_decision / visibility / exposure | ✅ |

**验收**：`tests/capabilities/test_cap09_human_review.py`

---

## CAP-10 申诉（独立队列 + 人机协同） ✅

处罚/内容申诉独立队列；机审高置信自动驳回，低置信送人审；申诉期间限制维持。

| 交付项 | 状态 |
|--------|------|
| `POST /v1/appeals`（penalty / content） | ✅ |
| `GET /v1/appeals`、`GET /v1/appeals/{id}` | ✅ |
| `POST /v1/appeals/{id}/claim`、`/decide` | ✅ |
| 机审路由（高置信 auto_reject，否则 pending_human） | ✅ |
| 申诉期间处罚仍生效（`appealing=true`） | ✅ |
| 申诉批准撤销处罚 / 恢复内容可见性 | ✅ |

**验收**：`tests/capabilities/test_cap10_appeals.py`

---

## CAP-11 Webhook 通知 ✅

业务订阅事件；关键节点异步投递，支持签名、重试与投递查询。

| 交付项 | 状态 |
|--------|------|
| `POST/GET/DELETE /v1/webhooks/subscriptions` | ✅ |
| `GET /v1/webhooks/events`、`GET /v1/webhooks/deliveries` | ✅ |
| `POST /v1/webhooks/deliveries/{id}/retry` | ✅ |
| 事件：`content.governance_completed`、`content.exposure_changed` | ✅ |
| 事件：`user.penalty_changed`、`appeal.status_changed`、`review.task_created` | ✅ |
| HMAC 签名 + 失败重试（最多 3 次） | ✅ |

**验收**：`tests/capabilities/test_cap11_webhooks.py`

---

## CAP-12 策略管理 CRUD ✅

内容规则、标签路由、注册规则的策略版本管理与运行时激活。

| 交付项 | 状态 |
|--------|------|
| `POST/GET/PUT/DELETE /v1/strategies` | ✅ |
| `POST /v1/strategies/{id}/activate`、`/deactivate` | ✅ |
| 域：`content`（bundle 规则）、`routing`、`register` | ✅ |
| 激活后即时生效；同 app/domain/bundle 仅一条 active | ✅ |
| 版本号递增、active 策略不可删 | ✅ |

**验收**：`tests/capabilities/test_cap12_strategy_crud.py`

---

## CAP-32 策略治理元数据（版本 / 归属 / 日志）✅

在 CAP-12 运行时能力之上，补齐策略「产品化」管理：配置版本快照、责任人/业务归属、目标与预期效果、操作审计。

| 交付项 | 状态 |
|--------|------|
| `strategy_policy_versions` 表：每次配置变更留存快照 | ✅ |
| 策略头字段：`owner_name`、`business_owner`、`goal_summary`、`expected_effect` | ✅ |
| `GET /v1/strategies/{id}/versions`、`/activity` | ✅ |
| 创建/更新/激活/停用/删除写入 `operation_logs`（`entity_type=strategy_policy`） | ✅ |
| `POST /v1/admin/strategies/seed-demo` 演示策略 | ✅ |
| 管理台策略详情：影响 / 版本 / 归属目标 / 配置日志 | ✅ |
| SQLite 旧库补丁：`successor_standard_key`、策略归属列 | ✅ |

**验收**：`tests/capabilities/test_cap32_strategy_governance.py`

---

## CAP-33 策略细粒度生效与模型链路 ✅

策略配置 schema v2：按产品/场景限定生效范围；处置绑定人审/申诉队列；送人审前模型预审/建议与模型或人工质检。

| 交付项 | 状态 |
|--------|------|
| `config.schema_version=2`：`scope`、`model_pipeline`、规则级 `scope`/`disposition` | ✅ |
| 运行时按产品（由 App 产品场景推导）与 scene 过滤规则 | ✅ |
| `review` 命中写入指定 `queue_key`；`model_hints` 供审核参考 | ✅ |
| 模型槽位模式：`inherit` / `off` / `advisory` / `enforce`（质检含 `human`、`model_advisory`） | ✅ |
| `GET /v1/strategies/schema`、`POST /build-config` 支持范围/队列/链路参数 | ✅ |
| 管理台创建表单：生效范围、队列、模型链路；详情 Tab「生效与链路」 | ✅ |

**验收**：`tests/capabilities/test_cap33_strategy_scope.py`

---

## CAP-34 治理可观测与申诉链路跟进 ✅

人审/申诉展示模型参考；申诉提交接入策略队列与申诉模型槽位；内容 trace 展示策略解析。

| 交付项 | 状态 |
|--------|------|
| 人审任务列表/详情 API 含 `model_hints`；管理台可展开「模型参考」 | ✅ |
| 申诉提交：`appeal_pre_review` / `appeal_qc` + 策略 `appeal_queue_key` 写入 `extra_json` | ✅ |
| 申诉 API 返回 `queue_key`、`model_hints`；队列匹配支持任务级 `queue_key` 钉选 | ✅ |
| 机审写入 `governance_resolution`；内容 trace 时间线含「策略解析」 | ✅ |
| 管理台内容下钻展示策略解析摘要 | ✅ |

**验收**：`tests/capabilities/test_cap34_governance_observability.py`

---

## CAP-13 数据看板 API ✅

按 app 聚合内容治理、人审、申诉、处罚、Webhook、策略、注册等核心指标。

| 交付项 | 状态 |
|--------|------|
| `GET /v1/dashboard/summary?app_id=` | ✅ |
| 内容：总量、决策/可见性/场景/曝光分布 | ✅ |
| 人审/申诉队列状态统计 | ✅ |
| 处罚、Webhook 投递、策略、注册事件统计 | ✅ |

**验收**：`tests/capabilities/test_cap13_dashboard.py`

---

## CAP-14 管理 UI ✅

React 管理台，对接 CAP-09/10/12/13 API；由 FastAPI 托管静态资源。

| 交付项 | 状态 |
|--------|------|
| `/admin` SPA（看板 / 人审 / 申诉 / 策略） | ✅ |
| 人审队列：列表、认领、裁定 | ✅ |
| 申诉队列：列表、认领、裁定 | ✅ |
| 策略管理：列表、创建、激活/停用/删除 | ✅ |
| 数据看板：按 app_id 聚合指标 | ✅ |
| 源码 `admin/`，构建产物 `cgrc/static/admin/` | ✅ |

**验收**：`tests/capabilities/test_cap14_admin_ui.py`

**构建**：`cd admin && npm install && npm run build`

---

## 当前焦点

**CAP-01 ~ CAP-15 全部完成** — 接入后台、RBAC 与看板下钻已闭环。

---

## CAP-15 接入管理 / 看板下钻 / 用户与权限 ✅

| 交付项 | 状态 |
|--------|------|
| `POST/GET/PUT/DELETE /v1/admin/apps` | ✅ |
| `POST/GET/PUT/DELETE /v1/admin/reviewers` + batch | ✅ |
| `GET /v1/admin/me` + `GET /v1/admin/permissions/catalog` | ✅ |
| RBAC：平台管理员 / 业务管理员 / 主管 / 审核员 + 细粒度权限 | ✅ |
| `GET /v1/dashboard/content` 内容下钻 | ✅ |
| 看板指标百分比 + 可点击下钻 | ✅ |
| 管理台 App / 账号下拉（非手输） | ✅ |
| App 接入页、用户管理页（角色 + 权限勾选 + 批量录入） | ✅ |
| 前端路由按权限守卫 | ✅ |

**验收**：`tests/capabilities/test_cap15_admin_platform.py`（108 tests 全绿）

---

## 当前焦点

**CAP-15 已完成** — 接入后台、RBAC 与看板下钻已闭环。

---

## CAP-16 管理台精细化 ✅

| 交付项 | 状态 |
|--------|------|
| 操作审计日志 `GET /v1/admin/audit-logs` + 看板 `GET /v1/dashboard/activity` | ✅ |
| 人审/申诉队列配置 `GET/POST /v1/admin/queues` + `seed-demo` | ✅ |
| 人审列表按 `queue_key` 筛选 | ✅ |
| 策略模板 `GET /v1/strategies/templates` | ✅ |
| 接入规范 `GET /v1/admin/integration-spec` | ✅ |
| 细粒度权限（认领/裁定/日志/队列等） | ✅ |
| 内容明细含创建/更新时间 | ✅ |
| 管理台：看板日志、队列下拉、策略模板、接入规范 | ✅ |
| 队列配置页字段中文化（场景/策略包/状态/类型） | ✅ |
| 用户队列授权 `queue_keys` | ✅ |
| App integration_json 持久化 | ✅ |

**验收**：`tests/capabilities/test_cap16_admin_ops.py`（116 tests 全绿）

---

## CAP-17 运营闭环 ✅

| 交付项 | 状态 |
|--------|------|
| 申诉认领/裁定审计 `appeal_claim` / `appeal_decide` | ✅ |
| App 接入配置 → Webhook 订阅自动同步 | ✅ |
| 管理台：操作日志页 `/audit-logs` | ✅ |
| 管理台：队列配置页 `/queues` | ✅ |

**验收**：`tests/capabilities/test_cap17_operations.py`

---

## CAP-18 看板下钻（Webhook / 注册） ✅

| 交付项 | 状态 |
|--------|------|
| `GET /v1/dashboard/webhooks` 投递明细（按 status 筛选） | ✅ |
| `GET /v1/dashboard/registrations` 注册事件明细 + 决策分布 | ✅ |
| 注册事件持久化 `decision` 字段 | ✅ |
| 看板卡片可点击下钻 Webhook / 注册 | ✅ |
| 管理台 `/webhooks`、`/registrations` 明细页 | ✅ |

**验收**：`tests/capabilities/test_cap18_dashboard_drilldown.py`

---

## CAP-19 内容检索 & 治理链路 ✅

| 交付项 | 状态 |
|--------|------|
| 内容明细支持关键词 / 内容ID / 业务ID / 作者 / trace 检索 | ✅ |
| `GET /v1/dashboard/content/{content_id}/trace` 治理链路聚合 | ✅ |
| 链路含机审结果、人审、审计、Webhook、申诉时间线 | ✅ |
| 管理台内容明细检索表单 + 行点击链路侧栏 | ✅ |

**验收**：`tests/capabilities/test_cap19_content_search_trace.py`

---

## CAP-20 操作日志检索 & 人审测试队列 ✅

| 交付项 | 状态 |
|--------|------|
| 操作日志支持 `q` / `action` / `operator_id` / `entity_id` 检索 | ✅ |
| 返回正确 `total` 计数（非分页条数） | ✅ |
| 新增人审「测试队列」预设 `review_test_demo` | ✅ |
| `POST /v1/admin/queues/seed-demo-review`（审核员可调用） | ✅ |
| 管理台操作日志检索表单 + 人审页「创建测试队列」 | ✅ |

**验收**：`tests/capabilities/test_cap20_audit_search_review_queue.py`

---

## CAP-21 词库 & 策略表单配置 ✅

| 交付项 | 状态 |
|--------|------|
| 词库 CRUD `GET/POST/PUT/DELETE /v1/admin/wordlists` + 演示种子 | ✅ |
| 策略 `contains_wordlist` 条件 + 激活时同步词表到运行时 | ✅ |
| `POST /v1/strategies/build-config` 表单选项生成 config | ✅ |
| 管理台「词库管理」页 + 策略页「表单配置 / 代码模板」双模式 | ✅ |

**验收**：`tests/capabilities/test_cap21_wordlist_strategy_builder.py`

---

## CAP-22 路由健康检查 ✅

| 交付项 | 状态 |
|--------|------|
| OpenAPI 含 wordlists / build-config / trace 等关键路由 | ✅ |
| bootstrap 检测旧服务 404 并提示 restart | ✅ |
| cursor-doctor / smoke 覆盖新 API | ✅ |

**验收**：`tests/capabilities/test_cap22_route_inventory.py`

---

## CAP-23 词表看板 & 板块优化 ✅

| 交付项 | 状态 |
|--------|------|
| `GET /v1/dashboard/wordlists` 词表下钻（词条数、策略引用） | ✅ |
| 看板 summary 含 `wordlists` 统计与词条分布 | ✅ |
| 看板词表卡片 + 词条分布面板 + 操作日志「查看全部」 | ✅ |
| 词库页统计卡片、策略引用列、词条展开 | ✅ |
| 策略页空词表跳转词库；队列页可创建人审测试队列 | ✅ |

**验收**：`tests/capabilities/test_cap23_wordlist_dashboard.py`

---

## CAP-24 策略处置细化 & 影响统计 ✅

| 交付项 | 状态 |
|--------|------|
| 内容处置：拦截、送人审、下沉、折叠、仅自见、通过 | ✅ |
| 优先级分级 P0–P3（映射明确 priority 数值） | ✅ |
| 策略阈值：点赞数 / 举报数 ≥ 条件 | ✅ |
| 部分处置支持私信推送（`content.disposition_notify` Webhook） | ✅ |
| `GET /v1/strategies/{id}/impact` 单策略命中统计 | ✅ |
| `GET /v1/dashboard/strategies` 看板策略影响列表 | ✅ |
| 策略页表单细化 + 行点击影响侧栏；看板 Top 命中表 | ✅ |

**验收**：`tests/capabilities/test_cap24_strategy_disposition.py`

---

## CAP-25 人审队列概览重构 ✅

| 交付项 | 状态 |
|--------|------|
| `GET /v1/reviews/queues/overview` 各队列送人审/待审/已审统计 | ✅ |
| 人审页默认队列列表 + 时间范围（今天/近7天/自定义） | ✅ |
| 点击进入队列后展示任务列表 + 状态筛选 | ✅ |
| `GET /v1/reviews?queue_key=` 返回队列 stats 与任务明细 | ✅ |

**验收**：`tests/capabilities/test_cap25_review_queue_overview.py`

---

## CAP-26 申诉队列概览重构 ✅

| 交付项 | 状态 |
|--------|------|
| `GET /v1/appeals/queues/overview` 各队列申诉量/待人工/已审统计 | ✅ |
| 申诉页默认队列列表 + 时间范围（今天/近7天/自定义） | ✅ |
| 点击进入队列后展示申诉列表 + 状态筛选 | ✅ |
| `GET /v1/appeals?queue_key=` 返回队列 stats 与申诉明细 | ✅ |
| 认领后状态仍为 `pending_human`，按认领人展示裁定操作 | ✅ |

**验收**：`tests/capabilities/test_cap26_appeal_queue_overview.py`

---

## CAP-27 看板清晰化 & 机审能力规划 ✅

| 交付项 | 状态 |
|--------|------|
| 看板分区（内容 / 人审申诉 / 策略词库）与中文枚举说明 | ✅ |
| 词库「张」与词条「条」分开展示，分布图标注单位 | ✅ |
| 人审 `awaiting` = 待认领 + 已认领待裁；申诉对齐 `unclaimed` / `claimed` | ✅ |
| 申诉队列概览增加「已认领待裁」统计 | ✅ |
| 申诉机审路由按 App 可配置（`integration.appeal_machine_review`） | ✅ |
| 管理台 App 接入页申诉机审配置表单 | ✅ |
| 看板展示 CAP-27 路线图（大模型预审、模型质检、可配置申诉机审） | ✅ |
| 内容治理链路接入 LLM 预判断 / 模型质检节点 | ✅ |

**验收**：`tests/capabilities/test_cap27_dashboard_clarity.py`、`tests/capabilities/test_cap27_appeal_machine_config.py`、`tests/capabilities/test_cap31_content_model_pipeline.py`

---

## CAP-28 治理标准 Wiki（管理与查询）✅

类 Wiki 的治理标准库：版本管理、责任人/业务方、业务板块、生效日期、会议纪要确认、管理需求与效果跟踪；可关联 `policy_bundle` 与策略/词库/队列等模块。

| 交付项 | 状态 |
|--------|------|
| 标准 CRUD + 多条件查询（关键词/板块/状态/业务方） | ✅ |
| 版本链：新建版本、编辑草稿、激活生效、替代旧版 | ✅ |
| 版本字段：规则正文、管理需求、预期/实际效果、变更说明 | ✅ |
| 会议纪要确认（主题/时间/参会人/纪要链接/确认人） | ✅ |
| 管理需求效果项（编号/指标/目标/实际/验证方式/状态） | ✅ |
| 管理台「标准管理」页（查询 + 详情 Tab） | ✅ |
| 权限 `view_standards` / `manage_standards` | ✅ |
| `POST /v1/admin/standards/seed-demo` 演示数据（`repair=true` 可修复未激活历史数据） | ✅ |
| 版本提交确认：草稿 → 待确认（`POST .../submit`） | ✅ |
| 复审到期提醒：`GET /admin/standards/review-due` | ✅ |
| 管理台：版本流转步骤条 + 复审提醒横幅 | ✅ |
| 版本链展示 + 版本字段对比（管理台） | ✅ |
| 标准废止（`PUT` 更新 status=deprecated） | ✅ |
| 标准变更审计：写操作日志 + `GET .../activity` | ✅ |
| 管理台「变更记录」Tab + 操作日志页标准筛选 | ✅ |
| 标准与策略包/模块联动跳转（`?bundle=` 筛选） | ✅ |
| 废止替代链路：`successor_standard_key` 字段 + 管理台跳转 | ✅ |
| 管理台列表：状态 / 板块筛选芯片 + 搜索防抖 | ✅ |

**API**：`/v1/admin/standards` 及 `/versions`、`/submit`、`/activate`、`/review-due`、`/activity` 子资源

**验收**：`tests/capabilities/test_cap28_governance_standards.py`

---

## CAP-29 治理助手（只读咨询）✅

运营人员在管理台向助手提问：查询、分析、建议与咨询；**不代执行**任何配置或处置操作。

| 交付项 | 状态 |
|--------|------|
| 权限 `use_assistant` + App 范围校验（复用 RBAC / `app_ids`） | ✅ |
| 只读 Tool：看板概览、内容检索/链路、操作日志、标准查询 | ✅ |
| `POST /v1/admin/assistant/chat` + `GET .../capabilities` | ✅ |
| 自有模型 API 代理（`assistant.base_url` 可配置；空则离线模式） | ✅ |
| 助手对话审计 `assistant_turn`，90 天保留 | ✅ |
| 管理台浮动助手对话 UI（无执行按钮） | ✅ |

**不在本能力范围**：写操作、一键执行、CAP-27 治理链路 LLM 节点

**验收**：`tests/capabilities/test_cap29_assistant.py`

---

## CAP-30 模型接口配置中心 ✅

统一管理四个模型槽位（内容预审/质检、申诉预审/质检）；平台默认 + App 覆盖。

| 交付项 | 状态 |
|--------|------|
| 槽位目录 `GET /v1/admin/model-config/catalog` | ✅ |
| 平台默认 `GET .../platform-defaults`（config.yaml） | ✅ |
| App 配置查询/保存 `GET/PUT /v1/admin/model-config?app_id=` | ✅ |
| `integration.model_endpoints` 持久化与规范化 | ✅ |
| 管理台「模型配置」页 | ✅ |

**说明**：内容/申诉治理链路已支持离线兜底与可配置 LLM；未配置 endpoint 时走离线标记词。

**验收**：`tests/capabilities/test_cap30_model_config.py`

---

## 当前焦点

CAP-34 已落地可观测与申诉策略链路；助手离线模式已支持解读 `governance_resolution` 与时间线中的策略/模型/申诉节点。后续可增强申诉质检独立队列任务、策略冲突优先级。
