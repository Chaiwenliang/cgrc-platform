# CGRC 内容治理中台 · 运营配置手册

> **适用对象**：平台管理员、业务管理员、审核员、接入开发  
> **管理台地址**：`http://<host>:8000/admin`  
> **核心理念**：先定标准方向 → 再配机审参数 → 队列承接人审 → 全链路留痕可追溯

---

## 一、一分钟看懂

每个接入 App 的治理交付，本质是 **一条可审计的流水线**：

```mermaid
flowchart LR
  subgraph 配置层
    A[App 接入] --> B[治理标准]
    B --> C[词库]
    C --> D[策略]
    D --> E[队列]
    E --> F[模型]
  end
  subgraph 运行层
    G[内容提交 API] --> H[机审分流]
    H -->|高置信| I[直接结案]
    H -->|存疑 review| J[人审队列]
    J --> K[人工裁定]
    K --> I
  end
  subgraph 追溯层
    I --> L[内容明细]
    J --> L
    K --> L
    L --> M[操作日志]
  end
  D --> H
  E --> J
  F --> H
```

| 你要达成的结果 | 需要完成的配置 |
|----------------|----------------|
| 业务内容能被机审自动处理 | App + 词库 + **激活的策略** |
| 边界 case 有人对照标准裁定 | 标准（绑定队列）+ 人审队列 + 审核员账号 |
| 用户可申诉且有人处理 | 申诉队列 + 申诉机审配置 + 申诉标准 |
| 出问题能查清楚谁做了什么 | 内容明细时间线 + 操作日志（自动写入） |

---

## 二、模块地图与关联

### 2.1 管理台导航一览

| 分组 | 页面 | 路径 | 谁常用 | 一句话作用 |
|------|------|------|--------|------------|
| 总览 | 业务看板 | `/` | 全员 | 指标、队列积压、近期操作入口 |
| 治理配置 | App 接入 | `/apps` | 平台/业务管理员 | 登记 App、产品 scene、Webhook、运营页路径 |
| | 标准管理 | `/standards` | 业务管理员 | 写治理目标与条文，**绑定策略包/队列**（不驱动机审） |
| | 词库管理 | `/wordlists` | 业务管理员 | 维护关键词，供策略引用 |
| | 策略管理 | `/strategies` | 业务管理员 | 机审规则：命中条件 + 处置动作 + 送人审队列 |
| | 队列配置 | `/queues` | 业务管理员 | 人审/申诉任务路由 + **人工处置选项** |
| | 模型配置 | `/models` | 业务管理员 | 四槽位 LLM：预审/质检（辅助或参与机审） |
| 日常运营 | 人审队列 | `/reviews` | 审核员 | 认领、推流审核、对照参考标准裁定 |
| | 申诉队列 | `/appeals` | 审核员 | 申诉认领与裁定 |
| | 内容明细 | `/content` | 运营/管理员 | 检索内容 + **治理时间线**（正向/反向追溯核心） |
| 系统 | 操作日志 | `/audit-logs` | 管理员 | 配置变更与运营操作审计 |
| | 用户管理 | `/users` | 平台管理员 | 账号、角色、App 授权、队列权限 |

### 2.2 模块依赖关系（配置顺序）

**必须按此顺序配置**，否则会出现「策略送了人审但队列是 0」「审核页没有参考标准」等问题。

```mermaid
flowchart TB
  subgraph step1["① App 接入"]
    APP["登记 app_key / product / scene"]
  end
  subgraph step2["② 治理标准"]
    STD["目标 + 条文 + 绑定策略包/队列/scene"]
  end
  subgraph step3["③ 词库 + 策略"]
    WL["词表 list_key"]
    STR["规则 + action + review_queue_key"]
    WL --> STR
  end
  subgraph step4["④ 队列 + 模型"]
    QUE["匹配 scene/bundle + human_dispositions"]
    MOD["content_pre_review / qc 等槽位"]
  end
  subgraph step5["⑤ 运营就绪"]
    USR["审核员账号 + 队列权限"]
    WH["Webhook + 运营页路径"]
  end

  APP --> STD
  STD --> WL
  STD --> STR
  STR --> QUE
  STR --> MOD
  QUE --> USR
  APP --> WH
```

### 2.3 三条「软关联」必须对齐

配置时记住这三条连线，交叉检查即可大幅降低配置错误：

```
标准.policy_bundle  ←→  策略.bundle
标准.bound_queue_keys  ←→  策略.disposition.review_queue_key
队列.human_dispositions  ←→  策略机审 action（机审能做什么，人审就能选什么）
```

| 关联 | 正向检查 | 反向追溯 |
|------|----------|----------|
| 标准 ↔ 策略包 | 标准页「关联模块」→ 策略列表 | 策略页「关联标准」面板 |
| 标准 ↔ 队列 | 标准绑定 `bound_queue_keys` | 队列编辑页「引用本队列的标准」 |
| 策略 ↔ 队列 | 策略 disposition 填 `review_queue_key` | 人审任务 `queue_key` + 队列匹配规则 |
| 词表 ↔ 策略 | 策略规则引用 `list_key` | 词库页 `strategy_refs` |

---

## 三、核心概念（读一遍即可）

### 3.1 标准 vs 策略 vs 队列

| 概念 | 管什么 | 不做什么 |
|------|--------|----------|
| **治理标准** | 业务目的、裁定条文、绑定范围 | **不参与**机审命中计算 |
| **策略 + 词表** | 命中词/阈值/scope、机审 action、送人审队列 | 不替代标准写「为什么这样裁」 |
| **队列** | 任务路由匹配、人审可选处置（pass/boost/demote/block…） | 不定义命中规则 |

### 3.2 机审分流（置信模型）

| 策略 action | 机审行为 | 是否进人审 |
|-------------|----------|------------|
| `block` / `pass` / `demote` / `fold` / `author_only` | 高置信，**直接结案** | 否 |
| `review` | 存疑或规则要求复核 | **是** → `review_queue_key` |

人审员在队列里看到的「参考标准」，来自标准对队列/scene 的**显式绑定**，不是机审命中项。

### 3.3 统一处置（Disposition）

机审策略 action 与人审按钮共用同一套 key（如 `pass_boost` 推热、`demote` 打压）。  
**人审可选按钮在队列配置** → 字段「人工处置选项」；留空则默认「通过 + 驳回」。

---

## 四、分步配置指南（新 App 从零到交付）

以下以接入 App `my_app` 为例。每步完成后可在 **业务看板** 或 **自检清单** 打勾。

### 步骤 1：App 接入（`/apps`）

**操作**

1. 顶部选 **当前账号**（需有 `manage_apps` 权限）。
2. **新建 App**：填写 `app_key`（如 `my_app`）、显示名。
3. **产品 / 场景**：至少配置一个 product（如 `feed`）并勾选 scene（`post` / `comment` / `ad`）。
4. 保存后，顶部 **接入 App** 下拉应出现该 App。

**验收**

- [ ] `app_key` 与业务侧 API 请求体一致  
- [ ] 业务将要提交的 `scene` 均已登记  

**关联**

- 未登记 scene 的 submit 会被拒绝 → 步骤 5 API 联调失败。

---

### 步骤 2：治理标准（`/standards`）

**操作**

1. 切换 App 为 `my_app`。
2. **新建标准**（或用「加载演示数据」参考模板）：
   - **目标 / 预期效果**：写清「为什么要管、管到什么程度」。
   - **条文**：审核员可引用的具体准则。
   - **绑定策略包**（`policy_bundle`）：如 `default`、`strict`。
   - **绑定人审队列**（`bound_queue_keys`）：如 `review_post_default`（队列需步骤 4 创建）。
   - **绑定场景**（`bound_scenes`）：如 `post`、`comment`。
3. 版本发布为 **生效（active）**。

**验收**

- [ ] 至少 1 条内容安全类 + 1 条人审裁定类标准（按需）  
- [ ] `bound_queue_keys` 与后续策略/队列 key 一致  

**关联**

- 标准 **不驱动机审**；但人审/申诉工作台靠它展示「参考标准」。  
- 标准页可跳转关联的策略、队列。

---

### 步骤 3：词库（`/wordlists`）

**操作**

1. **新建词表**：`list_key`（如 `violent_words`）、显示名。
2. 录入词条（每行一词）或导入。
3. 记下 `list_key`，供策略引用。

**验收**

- [ ] 词表状态可用  
- [ ] 词库页能看到「被哪些策略引用」（配置策略后回查）

**关联**

- 策略规则通过 `list_key` 引用词表 → 命中后触发 disposition。

---

### 步骤 4：策略（`/strategies`）

**操作**

1. **新建策略**（建议先用「表单向导」）：
   - **策略包**（`bundle`）：与标准绑定一致，如 `default`。
   - **规则**：引用词表 `list_key`、阈值、scope（产品/scene 可留空=不限）。
   - **处置 action**：
     - 明确违规 → `block`
     - 需人工判断 → `review` + **`review_queue_key`**（如 `review_post_default`）
     - 推荐曝光调整 → `demote` / `pass_boost` 等
   - **模型管道**（可选）：`advisory`（仅 hints）或 `enforce`（参与机审结论）。
2. **激活策略**（inactive → active）。

**验收**

- [ ] `review` 规则已填 `review_queue_key`  
- [ ] 策略页「链路面板」能看到关联标准  
- [ ] 策略影响看板有命中统计（有流量后）

**关联**

```
标准.bundle ──→ 策略.bundle
策略.review_queue_key ──→ 队列.queue_key
词表.list_key ──→ 策略规则
```

---

### 步骤 5：队列（`/queues`）

**操作**

1. **新建人审队列**（`queue_kind = review`）：
   - `queue_key`：如 `review_post_default`
   - **匹配场景**：`post`（不勾选=不限）
   - **匹配策略包**：`default`（与策略 bundle 对齐）
   - **匹配状态**：`pending`、`in_progress`
   - **人工处置选项**：按场景选择 preset  
     - 仅安全：通过 / 驳回  
     - 推荐曝光：通过 / 推热 / 打压 / 折叠 / 拦截（见 `review_exposure` 演示队列）
2. **新建申诉队列**（`queue_kind = appeal`）：匹配申诉 scene / 状态 `pending_human`。
3. 优先级数字越小越优先；策略未指定 `review_queue_key` 时，靠匹配规则兜底路由。

**验收**

- [ ] 策略里引用的每个 `review_queue_key` 都存在且为 review 类型  
- [ ] 队列编辑页「引用本队列的标准」非空（与步骤 2 对齐）  

**关联**

- 人审工作台按钮 = 队列 `human_dispositions`  
- 标准 `bound_queue_keys` 决定审核页展示哪些条文  

---

### 步骤 6：模型（`/models`，可选）

**操作**

1. 四槽位按需启用：`content_pre_review`、`content_qc`、`appeal_pre_review`、`appeal_qc`。
2. 模式说明：
   - `off`：不用模型  
   - `advisory`：写入 `model_hints`，**不改变**机审结论  
   - `enforce`：可合并进机审决策（可能送人审或拦截）  
3. 可继承平台默认或填 App 级 endpoint（密钥仅后端保存）。

**验收**

- [ ] 未配模型时，链路应与改造前一致（纯规则机审）  
- [ ] 启用后，内容时间线出现 `model` 节点  

---

### 步骤 7：用户与权限（`/users`）

**操作**

1. **平台管理员**：`role = platform_admin`，`app_ids = []`（全 App）。
2. **业务管理员**：`app_admin` + 授权 `app_ids: ["my_app"]`。
3. **审核员**：`reviewer` + `app_ids` + 可选 `queue_keys` 收窄队列。

**验收**

- [ ] 审核员登录后仅能看到授权 App/队列  
- [ ] 顶部账号切换后，权限与菜单一致  

---

### 步骤 8：API 联调与 Webhook（`/apps` 配置 Tab）

**业务侧必做**

```http
POST /v1/content/submit
Headers: X-App-Id / 请求体 app_id
Body: scene, biz_content_id, content, context.user_id
```

轮询直到：

```http
GET /v1/content/{content_id}/visibility
→ governance_status = completed
```

**管理台配置**

| 项 | 说明 |
|----|------|
| Webhook URL | 接收 `content.governance_completed` 等事件 |
| 审核运营页路径 | 默认 `/reviews`，可改相对路径 |
| 申诉运营页路径 | 默认 `/appeals` |
| 自检清单 | 勾选数据质量项（`biz_content_id`、`user_id` 等） |

**验收**

- [ ] 测试提交 1 条 post + 1 条 comment 走通机审  
- [ ] 含触发词内容产生人审任务（若策略配了 review）  
- [ ] Webhook 投递可在看板/Webhooks 页查看  

---

## 五、日常运营操作

### 5.1 人审队列（`/reviews`）

```mermaid
sequenceDiagram
  participant 审核员
  participant 人审队列
  participant 工作台
  participant 内容库

  审核员->>人审队列: 选择队列 → 进入推流审核
  人审队列->>工作台: 拉取下一条（可自动认领）
  工作台->>审核员: 展示正文 + 机审结论 + 参考标准
  审核员->>工作台: 选择处置按钮 + 可选备注
  工作台->>内容库: 写入治理结论 + 审计日志
  工作台->>人审队列: 自动下一条
```

| 操作 | 说明 |
|------|------|
| 进入推流审核 | 单屏连续审核，FIFO 推流 |
| 任务列表 | 查看积压、按状态筛选 |
| 认领 | `pending` → `in_progress` |
| 裁定 | 按队列配置的 disposition 按钮（非仅通过/驳回） |
| 参考标准 | 来自标准显式绑定，对照条文写备注 |

**待审合计** = 待认领 + 已认领待裁。

### 5.2 申诉队列（`/appeals`）

流程与人审类似。申诉可先经 **申诉机审**（App 配置 `appeal_machine_review`）自动驳回部分案件，其余进入 `pending_human`。

### 5.3 内容明细（`/content`）

1. 按 scene、决策、可见性、时间等筛选。
2. 点击一行 → 右侧 **治理链路侧栏**：
   - 当前处置结论（可见性、曝光 tier）
   - **时间线**（提交→模型→策略→机审→人审→Webhook→申诉→审计）
3. 可跳转「查看内容治理链路」深链。

---

## 六、留痕、记录与正反向推演

### 6.1 什么会自动留痕

| 留痕位置 | 记录什么 | 典型 action |
|----------|----------|-------------|
| **操作日志** `/audit-logs` | 人与系统的显式操作 | `strategy.update`、`standard_version_publish`、`review_decide`、`review_claim`、`appeal_decide` |
| **内容时间线** `/content` 侧栏 | 单条内容全生命周期 | `submit`、`strategy`、`governance`、`review`、`appeal`、`webhook`、`audit` |
| **策略配置日志** 策略详情 Tab | 策略版本快照 | 每次 config 变更 +1 version |
| **标准版本** 标准详情 | 条文历史 | draft → pending → active |
| **Webhook 投递** 看板下钻 | 回调成功/失败 | 业务侧对账 |
| **治理助手** | 咨询对话（90 天） | `assistant_chat`（只读，不产生处置） |

### 6.2 正向推演（配置 → 结果）

**问题**：「这条 post 为什么会进人审？」

```mermaid
flowchart TD
  A[内容明细 · 选中该 post] --> B[时间线 · strategy 节点]
  B --> C{action = review?}
  C -->|是| D[查看 hit_rule_id + review_queue_key]
  D --> E[策略管理 · 找到对应规则]
  E --> F[词库 · 确认命中词]
  C -->|否| G[查看 governance 节点 · 应已机审结案]
  D --> H[队列配置 · 确认队列匹配]
  H --> I[标准 · 确认 bound_queue 与参考条文]
```

**操作路径**：`内容明细` → 时间线 `strategy` → `策略管理`（按 bundle/规则 ID）→ `词库` → `队列配置` → `标准管理`。

### 6.3 反向推演（结果 → 责任与配置）

**问题**：「谁把这条内容驳回了？依据哪条配置？」

| 步骤 | 去哪里 | 查什么 |
|------|--------|--------|
| 1 | 内容明细 → 时间线 `review` 或 `audit` | `assignee_id`、`disposition_key`、备注 |
| 2 | 操作日志 | `entity_type=content`，`action=review_decide`，`operator_id` |
| 3 | 时间线 `review` 节点 | `queue_key` → 队列配置核对 |
| 4 | 时间线 `strategy` 节点 | 哪条规则送人审 / 机审直接 block |
| 5 | 标准管理 | 该队列绑定的参考条文（解释「应该怎么裁」） |

**问题**：「策略改了之后效果不对？」

| 步骤 | 去哪里 |
|------|--------|
| 1 | 策略详情 → **配置日志** / 版本 | 何时谁改了什么 |
| 2 | 操作日志 `strategy_policy` | `strategy.update` / `activate` |
| 3 | 看板 → 策略影响 | 命中量、按决策分布 |
| 4 | 内容明细抽样 | 命中规则是否与预期一致 |

### 6.4 时间线节点速查

| kind | 含义 | 关键字段 |
|------|------|----------|
| `submit` | 业务提交 | scene、author、biz_content_id |
| `model` | 模型预审/质检 | recommendation、confidence、mode |
| `strategy` | 策略评估 | hit_rule_id、bundle、review_queue_key |
| `governance` | 机审结案 | governance_decision、visibility、exposure_tier |
| `review` | 人审任务 | queue_key、status、reviewer_note |
| `appeal` | 申诉 | 申诉类型、裁决 |
| `webhook` | 回调投递 | 事件类型、HTTP 状态 |
| `audit` | 审计条目 | action、operator |

---

## 七、按角色的「每天怎么用」

### 平台管理员

1. 录入 App、账号。  
2. 协助业务完成标准→策略→队列配置抽检。  
3. 看板盯积压、Webhook 失败、操作日志异常。  

### 业务管理员

1. 维护本 App 标准版本与策略激活状态。  
2. 词库更新后确认策略仍引用正确 `list_key`。  
3. 队列 disposition 与推荐/安全场景对齐。  

### 审核员

1. 顶部选账号 + App。  
2. `人审队列` / `申诉队列` → **进入推流审核**。  
3. 对照参考标准点选 disposition，备注写清依据。  
4. 疑难 case → `内容明细` 查时间线（或问治理助手，只读建议）。  

---

## 八、演示环境快速体验

| 项 | 值 |
|----|-----|
| 管理台 | `http://127.0.0.1:8000/admin` |
| 平台管理员 | `platform-admin` |
| 审核员 | `reviewer-1`（仅 `app_demo`） |
| 演示 App | `app_demo` |

**一键演示数据**（非生产环境可见「加载演示数据」按钮）：

- 队列：含 `review_test_demo`、`review_exposure` 等  
- 词库 / 标准 / 策略：演示包  
- **产生人审任务**：提交含 `suspect` 的 post → 进入测试队列  

---

## 九、配置完成自检清单（交付前勾选）

### App 级

- [ ] 产品 scene 与业务 submit 一致  
- [ ] 至少 1 套 active 策略覆盖主路径  
- [ ] review 规则均有对应队列  
- [ ] 标准已绑定队列 + bundle，审核页有参考标准  
- [ ] Webhook / 运营页路径已填（或明确不需要）  
- [ ] 审核员账号可登录并完成 1 次认领+裁定  

### 可追溯

- [ ] 抽样 1 条内容，时间线含 submit → strategy → governance（→ review 如有）  
- [ ] 裁定后操作日志有 `review_decide`，含 operator 与 disposition  
- [ ] 策略/标准变更有版本或 audit 记录  

### 处置一致性

- [ ] 策略含 `demote`/`pass_boost` 的，对应人审队列已配相同 disposition  
- [ ] 申诉链路：机审配置 + 申诉队列 + 申诉标准  

---

## 十、常见问题

| 现象 | 优先检查 |
|------|----------|
| 送人审但队列任务为 0 | 策略 `review_queue_key` 是否存在；队列 enabled；scene/bundle 匹配 |
| 审核页无参考标准 | 标准 `bound_queue_keys` / `bound_scenes`；标准是否 active |
| 机审全 pass 无拦截 | 策略是否 **active**；词表是否被规则引用；scope 是否过窄 |
| 人审只有通过/驳回 | 队列「人工处置选项」是否配置（默认仅 pass_normal + block） |
| Webhook 收不到 | App Webhook URL；`callback_events`；看板 Webhook 投递失败明细 |
| 助手无法改配置 | 设计如此：助手只读，需人工在管理台执行 |

---

## 十一、延伸阅读

| 文档 | 内容 |
|------|------|
| [DECISIONS.md](./DECISIONS.md) | 架构决策与治理意图模型 |
| [DISPOSITION-MODEL.md](./DISPOSITION-MODEL.md) | 统一处置 catalog |
| [UX-CONFIG-HEALTH-PLAN.md](./UX-CONFIG-HEALTH-PLAN.md) | 配置健康度（规划中） |
| [CAPABILITIES.md](./CAPABILITIES.md) | 能力验收清单 |
| [CURSOR-TEST-ENV.md](./CURSOR-TEST-ENV.md) | 本地测试环境 |

---

## 附录 A：配置数据流（单条内容）

```mermaid
sequenceDiagram
  participant Biz as 业务系统
  participant API as CGRC API
  participant Pol as 策略引擎
  participant Q as 队列
  participant Rev as 审核员
  participant Log as 审计/时间线

  Biz->>API: POST /content/submit
  API->>Pol: evaluate (词表/规则/模型)
  alt action = block/pass/demote...
    Pol->>API: 机审结案
    API->>Log: governance + audit
    API->>Biz: Webhook governance_completed
  else action = review
    Pol->>Q: 写入人审任务 (queue_key)
    Q->>Rev: 推流/认领
    Rev->>API: decide (disposition_key)
    API->>Log: review_decide + 更新时间线
    API->>Biz: Webhook（如配置）
  end
```

---

## 附录 B：管理台页面截图指引

在浏览器打开 `http://127.0.0.1:8000/admin`，顶部选择 **platform-admin** + **app_demo**，可对照本手册截图存档：

| 图号 | 页面 | URL |
|------|------|-----|
| 图1 | 业务看板 | `/` |
| 图2 | App 接入（含七步引导） | `/apps` |
| 图3 | 标准管理 | `/standards` |
| 图4 | 策略管理（链路面板） | `/strategies` |
| 图5 | 队列配置（人工处置） | `/queues` |
| 图6 | 人审队列推流 | `/reviews?queue=review_test_demo&mode=stream` |
| 图7 | 内容明细 + 时间线侧栏 | `/content` |
| 图8 | 操作日志 | `/audit-logs` |

> 建议由运营负责人按上表补 8 张截图，放入 `docs/manual-images/`，文件名与上表图号一致，便于培训材料装订。

---

*文档版本：2026-06 · 与 CAP-36 Disposition 统一、C 方案标准→策略→队列 对齐*
