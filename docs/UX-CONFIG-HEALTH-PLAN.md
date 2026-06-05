# 治理配置体验优化规划（v0）

> 状态：**规划稿** | 目标读者：产品、运营、研发  
> 关联决策：`DEC-20250604-001`（C 方案）、`DEC-20250604-002`（治理意图与置信分流）

---

## 1. 背景与问题

运营同学在 **App 接入 → 标准 → 词表 → 策略 → 队列 → 模型 → 运营页** 链路上配置项多、引用关系隐式，常见问题：

| 典型事故 | 用户感知 |
|----------|----------|
| 策略 `review_queue_key` 指向不存在的队列 | 「明明配了送人审，队列一直是 0」 |
| scene 未在 App 登记，但策略/队列已配 | submit 失败或策略永不命中 |
| 标准绑了 A 队列，策略 disposition 指向 B 队列 | 人审看到的参考标准与队列不一致 |
| 词表 `list_key` 被策略引用但已删/未启用 | 规则静默失效 |
| 无 active 策略覆盖某 scene | 内容走默认 pass，以为「已治理」 |
| 分散 demo seed，引用关系不一致 | 演示/培训环境本身不可信 |

**本规划不追求消灭复杂度**，而是把错误从「线上 silent failure」前移到 **保存前拦截** 与 **配完后可自检**。

---

## 2. 目标与非目标

### 2.1 目标（可验收）

1. **配置健康度**：每个 App 一屏可见「缺什么 / 引用了什么不存在 / 可能冲突什么」。
2. **保存前校验**：策略、队列保存时阻断明显无效引用（v0 只做 hard error）。
3. **演示包一体化**：一次操作得到引用关系一致的 demo 治理包。
4. **角色化入口（可选二期）**：审核员默认不进配置菜单。

### 2.2 非目标（v0 不做）

- 策略 draft/发布、版本回滚
- 自动修复配置（仅诊断 + 深链，不 silent 改数据）
- 跨 App 配置复制 / 环境 diff
- 用 LLM 自动生成策略或标准正文

---

## 3. 分期路线图

```
Phase 0  规划对齐 + 规则清单冻结          ← 当前
Phase 1  健康度 v0（只读 API + 看板/App 卡片）  约 1～2 周
Phase 2  保存前校验 + 一键演示包              约 1～2 周
Phase 3  模拟路由 + 角色导航 + 策略模板默认    约 2～3 周
         ── 每阶段结束：小样本可用性验证 ──
```

### 3.1 阶段门禁（Go / No-Go）

| 阶段 | 通过标准 | 不通过则 |
|------|----------|----------|
| Phase 1 | 2 名未培训运营能在 5 分钟内读懂健康度卡片并找到修复入口 | 收窄规则数量，优先做「引用不存在」类 |
| Phase 2 | 故意配错 queue_key 的保存被阻断；演示包后健康度全绿 | 先只做演示包编排，校验延后 |
| Phase 3 | 模拟路由与真实任务进队一致率 100%（demo 场景） | 模拟路由不上线，仅保留健康度 |

---

## 4. 配置健康度 v0 — 规则清单

每条规则包含：**级别**、**检查逻辑**、**修复入口**、**实现依赖**。

级别：`error`（必须修）| `warn`（建议修）| `info`（提示）

### 4.1 App 接入层

| ID | 级别 | 规则 | 修复入口 |
|----|------|------|----------|
| APP-01 | error | 无已启用 product，或所有 product `scenes` 为空 | `/apps` → 配置 → 产品场景 |
| APP-02 | warn | Webhook URL 未配置 | `/apps` → Webhook |
| APP-03 | warn | 接入自检清单未完成（`checklist_completed` < spec 总数） | `/apps` → 自检清单 |
| APP-04 | info | 运营页路径未自定义（仍用默认 `/reviews`、`/appeals`） | `/apps` → 运营页 |

### 4.2 标准层

| ID | 级别 | 规则 | 修复入口 |
|----|------|------|----------|
| STD-01 | warn | App 下无任何 `status=active` 标准 | `/standards` 或 seed-demo |
| STD-02 | warn | active 标准 `bound_queue_keys` 中某 key 在队列配置中不存在或已停用 | `/standards` → 编辑绑定 |
| STD-03 | info | 人审/申诉队列有任务，但无标准显式绑定该 queue_key | `/standards` → 绑定队列 |

### 4.3 词表层

| ID | 级别 | 规则 | 修复入口 |
|----|------|------|----------|
| WL-01 | error | 某 **active 策略规则** 引用 `list_key`，词库中不存在 | `/strategies` 或 `/wordlists` |
| WL-02 | warn | 词库存在但 `enabled=false`，仍被 active 策略引用 | `/wordlists` |
| WL-03 | info | App 下无词库，且所有 active 策略仅靠 inline 关键词 | `/wordlists`（可选优化） |

### 4.4 策略层

| ID | 级别 | 规则 | 修复入口 |
|----|------|------|----------|
| STR-01 | error | active 策略规则 `action=review` 且 `disposition.review_queue_key` 非空，但队列不存在或非 `review` kind | `/strategies` → disposition |
| STR-02 | error | active 策略规则引用 `appeal_queue_key`，队列不存在或非 `appeal` kind | `/strategies` |
| STR-03 | warn | active 策略 `scope.scenes` 含某 scene，但 App products 未登记该 scene | `/apps` 或 `/strategies` scope |
| STR-04 | warn | 同一 `bundle` + `scene` 下多条 active 策略，且存在 overlapping 条件（v0 简化为：同 bundle 多 active content 策略即 warn） | `/strategies` |
| STR-05 | warn | App 已登记 scene（如 comment），但无 active 策略 scope 覆盖且无 routing 域 tag 映射 | `/strategies` |
| STR-06 | info | active 策略数为 0 | `/strategies` 或演示包 |

### 4.5 队列层

| ID | 级别 | 规则 | 修复入口 |
|----|------|------|----------|
| QUE-01 | error | 已启用 review 队列，但 `match_scenes` 与 `match_policy_bundles` 均为空（兜底过宽，易串队列） | `/queues` |
| QUE-02 | warn | 已登记 scene 无任一 enabled review 队列 `match_scenes` 覆盖（且存在 review 类 active 策略） | `/queues` |
| QUE-03 | warn | 存在 `appeal_penalty` / `appeal_content` 类型申诉，但无对应 appeal 队列或未启用 | `/queues` |
| QUE-04 | info | 队列已停用但仍被标准 `bound_queue_keys` 引用 | `/queues` 或 `/standards` |

### 4.6 跨层一致性（C 方案）

| ID | 级别 | 规则 | 修复入口 |
|----|------|------|----------|
| X-01 | warn | 策略 `review_queue_key=Q`，但无 active 标准 `bound_queue_keys` 含 Q | `/standards` 绑定 |
| X-02 | warn | 标准绑定 Q，但无 active 策略 disposition 指向 Q，且队列 match 也可能接不到该 scene 任务 | `/strategies` + `/queues` |
| X-03 | info | 演示/测试队列（如 `review_test_demo`）在生产 App 仍为 enabled | `/queues` 停用 |

### 4.7 模型层（轻量）

| ID | 级别 | 规则 | 修复入口 |
|----|------|------|----------|
| MOD-01 | info | 策略 rule 设 `model_pipeline.*.mode=enforce`，但 App 四槽位均为 off / 未配置 | `/models` |
| MOD-02 | info | 策略 QC 设 `human`，但未配置对应 review 队列 | `/strategies` |

**v0 规则上限：约 20 条**（上表取 error + 高价值 warn，info 可折叠展示）。

---

## 5. API 设计（Phase 1）

### 5.1 端点

```
GET /v1/admin/apps/{app_id}/config-health
```

**Query**

| 参数 | 说明 |
|------|------|
| `include` | 可选：`info`，默认仅 `error,warn` |

**Response 结构**

```json
{
  "app_id": "app_demo",
  "checked_at": "2026-06-04T16:00:00Z",
  "score": {
    "errors": 1,
    "warnings": 3,
    "infos": 2,
    "ok": 14
  },
  "summary": "1 项必须修复，3 项建议处理",
  "items": [
    {
      "id": "STR-01",
      "level": "error",
      "category": "strategy",
      "title": "送人审队列不存在",
      "detail": "策略「演示-高风险送人审」规则 R-demo-review 指向 review_unknown，队列配置中无此 key。",
      "fix_path": "/strategies",
      "fix_label": "打开策略管理",
      "refs": {
        "strategy_id": "...",
        "rule_id": "R-demo-review",
        "queue_key": "review_unknown"
      }
    }
  ],
  "pipeline": {
    "content_types": "ok",
    "standards": "warn",
    "wordlists": "ok",
    "strategies": "error",
    "queues": "ok",
    "models": "info"
  }
}
```

### 5.2 实现要点

- 新建 `cgrc/services/config_health_service.py`，**只读**聚合：
  - App products / integration
  - standards list
  - wordlists list
  - strategies list（解析 `config.rules[].disposition`）
  - queues list（review + appeal）
  - model endpoints（App integration）
- 复用 `queue_matcher.item_matches_queue` 做 Phase 3 模拟路由；Phase 1 不做。
- 权限：`manage_apps` 或 `view_dashboard` 可读；与现有 admin 权限一致。

### 5.3 前端展示位（Phase 1）

| 位置 | 形态 |
|------|------|
| **业务看板** 顶部 | 折叠卡片「App 配置健康度」；有 error 时顶栏黄条 |
| **App 接入** 详情/配置抽屉 | 与「治理链路概览」并列，点击问题项跳转 |
| 各配置页（Phase 2+） | 保存失败 toast 引用 rule id |

---

## 6. 保存前校验（Phase 2）

与 health check **共用规则函数**，在写 API 调用：

| 写操作 | 校验规则子集 |
|--------|--------------|
| `POST/PUT` 策略 | STR-01, STR-02, STR-03, WL-01 |
| `POST/PUT` 队列 | QUE-01（新建 review 队列时） |
| `POST/PUT` 标准 | STD-02 |

**行为**

- `error` → HTTP 400，`detail` 含 rule id + 中文说明
- `warn` → v0 **不阻断**；Phase 2 可选请求头 `X-Acknowledge-Warnings: true` 才允许保存

---

## 7. 一键演示包（Phase 2）

### 7.1 端点

```
POST /v1/admin/apps/{app_id}/seed-governance-demo-pack
```

**顺序（保证引用一致）**

1. `seed-demo` standards（repair=true）
2. `seed-demo` wordlists
3. `seed-demo` strategies
4. `seed-demo-review` + `seed-demo` appeal queues
5. （可选）`seed-comment-review-case` 产生一条人审任务

**响应**

```json
{
  "app_id": "app_demo",
  "steps": [
    { "step": "standards", "created": 3 },
    { "step": "wordlists", "created": 2 },
    { "step": "strategies", "created": 3 },
    { "step": "queues", "created": 0, "note": "already exists" }
  ],
  "health": { "errors": 0, "warnings": 0 }
}
```

### 7.2 前端

- **业务看板** + **App 接入**：按钮「加载完整演示治理包」（仅非生产 `demoSeedEnabled`）
- 完成后 CTA：「查看健康度」→「试提交一条内容」链到内容明细或文档

---

## 8. 模拟路由（Phase 3）

```
POST /v1/admin/apps/{app_id}/simulate-routing
Body: { "scene": "comment", "policy_bundle": "default", "status": "pending", "queue_key": null }
```

返回：匹配到的 review 队列列表（按 priority 排序）、是否会被某 active 策略命中（简化为 rule 预览）。

UI：队列配置页侧边「模拟一条任务会进哪个队列」。

---

## 9. 角色化导航（Phase 3，可选）

| 模式 | 可见菜单 | 默认首页 |
|------|----------|----------|
| 审核 | 人审、申诉、内容明细 | `/reviews?mode=stream` 或上次队列 |
| 配置 | 治理配置全组 + 看板 | `/` 或 `/apps` |
| 主管 | 看板 + 运营 + 配置只读 | `/` |

实现：前端 `Layout` 按 `operatorProfile.role` + localStorage `console_mode` 过滤 `NAV_GROUPS`；**不改权限后端**。

---

## 10. 验收指标

| 指标 | 基线（Phase 0 人工记录） | Phase 1 目标 | 测量方式 |
|------|--------------------------|--------------|----------|
| Time-to-first-review | 新 App 配到首条人审任务 | ↓ 50% | 演示包 + 计时 |
| 配置类 support 问题 | 周计数 | ↓ 30% | 工单/飞书关键词 |
| 无效引用保存次数 | — | 趋近 0 | STR-01/WL-01 触发日志 |
| 健康度 error 清零时间 | — | < 10 min（有文档） | 用户测试 |

**可用性测试（每阶段 4 人：2 新手 + 2 老手）**

- T1：从零加载演示包 → 健康度全绿  
- T2：故意删队列 key → 健康度指出 STR-01  
- T3：审核员找推流入口 ≤ 3 次点击  

---

## 11. 风险与对策

| 风险 | 对策 |
|------|------|
| 规则误报多，运营忽略 | v0 只上 error + 少量 warn；info 默认折叠 |
| 历史 App 一打开满屏红 | 分「必须修 / 建议修」；提供「仅看 error」筛选 |
| 与真实路由不一致 | 模拟路由单测对齐 `queue_matcher`；cap 测试覆盖 |
| 开发范围膨胀 | 严格三期；Phase 1 不上保存拦截 |
| 运营仍不会配，只是会看红字 | 每条 issue 必须带 fix_path + 一句「怎么修」 |

---

## 12. 待产品确认（Open Questions）

1. **warn 是否阻断保存？** 建议 v0 不阻断，v1 对 `STR-04` 重叠策略可选阻断。  
2. **健康度是否进 SLA/告警？** 建议先仅管理台展示，不做飞书推送。  
3. **演示包是否允许在生产 App 执行？** 建议仅 `environment != production` 显示按钮。  
4. **标准与策略双向绑定**：规划上推荐「标准绑 queue，策略只绑 bundle+scene」；是否在本迭代改 UI 文案统一，还是仅 health X-01 提示？  
5. **Phase 1 首页**：健康度放看板还是 App 接入为主？建议 **两处都放**，看板给主管，App 页给配置员。

---

## 13. 任务拆解（Phase 1 研发清单）

| 任务 | 负责 | 产出 |
|------|------|------|
| P1-1 冻结 v0 规则子集（15 条） | 产品 + 研发 | 本文 §4 打勾 |
| P1-2 `config_health_service` + 单测 | 后端 | `tests/capabilities/test_capXX_config_health.py` |
| P1-3 `GET config-health` API | 后端 | OpenAPI |
| P1-4 `ConfigHealthPanel` 组件 | 前端 | 看板 + App 页 |
| P1-5 问题项深链 | 前端 | query 如 `?highlight=strategy_id` |
| P1-6 文档 | 产品 | 运营一页纸「看懂健康度」 |

**建议 CAP 编号**：CAP-35 治理配置健康度（与 CAP-34 观测性并列）。

---

## 14. 相关代码与文档

| 模块 | 路径 |
|------|------|
| 治理链路 UI | `admin/src/components/AppIntegrationPipelinePanel.tsx` |
| 治理意图文案 | `admin/src/lib/governance-intent.ts` |
| 队列匹配 | `cgrc/services/queue_matcher.py` |
| 接入步骤 | `admin/src/lib/app-integration-labels.ts` → `APP_INTEGRATION_STEPS` |
| 分散 seed | `cgrc/api/admin_ops.py` |
| C 方案决策 | `docs/DECISIONS.md` DEC-20250604-001 |

---

## 15. 修订记录

| 日期 | 版本 | 说明 |
|------|------|------|
| 2026-06-04 | v0.1 | 初稿：规则清单 + 三期路线 + 验收指标 |
