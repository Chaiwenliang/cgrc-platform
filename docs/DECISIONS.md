# 架构决策记录

## DEC-20250601-001 Feed 排序
中台输出 exposure_tier + exposure_weight，业务 Feed 排序。

## DEC-20250601-002 申诉期间处罚
默认维持至申诉结案。

## DEC-20250601-003 新用户策略
默认常规范式，仅标签走 special bundle。

## DEC-20250601-005 App 接入与审核员管理
- 无「自助注册」：App 与账号均由管理员在管理台录入。
- **平台管理员**（admin + 空 app_ids）：管理全部 App、批量录入账号。
- **业务管理员**（admin + 授权 app_ids）：可自行录入所属 App，并配置产品 UGC 场景（post/comment/ad）。
- 顶部「当前账号」下拉选择操作者；App 下拉来自已录入 App。

## DEC-20250601-004 默认规模与技术栈
B 档 10万–50万/日；FastAPI + PostgreSQL + Redis + pytest。

## DEC-20250603-001 治理助手（只读咨询）
- **身份范围**：提问人仅能访问其 `app_ids` 授权范围内的 App，且仅能调用与其 `AdminPermission` 对应的只读数据工具。
- **只读**：助手不调用任何写 API（认领/裁定/策略启停/App 与用户 CRUD 等）；回复仅含分析结论与操作建议步骤，由用户在管理台自行执行。
- **模型**：统一经后端代理自有模型服务器（OpenAI 兼容 API）；`assistant.base_url` 为空时走离线汇总模式，不向公网模型发送数据。
- **审计**：每次对话写入 `operation_logs`，`entity_type=assistant_turn`，保留近 **90** 天（超期记录在对话时清理）。
- **与 CAP-27 分离**：治理链路机审 LLM 与运营咨询助手权限、调用链独立；助手默认无写权限，半自动执行需另开决策。

## DEC-20250603-002 模型接口四槽位
- **槽位**：`content_pre_review`、`content_qc`、`appeal_pre_review`、`appeal_qc`（预审与质检分内容/申诉）。
- **配置层级**：平台默认 `config.yaml` 的 `models.*`；App 级 `integration.model_endpoints` 可覆盖（含 `use_platform_default`）。
- **密钥**：`api_key` 仅存平台配置，不下发到管理台响应。
- **与助手分离**：`assistant.*` 仅供 CAP-29 咨询助手；四槽位供 CAP-27 治理链路（待接入）。
- **按需启用**：四槽位与助手默认 `enabled: false`；接口与管理台已预留，需要时再在 `config.yaml` 或「模型配置」页填写自有 API，未配置前不走模型调用（内容链路不启用槽位时与改造前一致）。

## DEC-20250603-003 策略治理元数据（CAP-32）
- **版本**：`strategy_policies.version` 为当前生效配置序号；每次 `PUT` 修改 `config` 时自动 +1，并在 `strategy_policy_versions` 留存变更前后快照（含 `change_summary`）。
- **归属与目标**：策略头表记录 `owner_name`、`business_owner`、`goal_summary`、`expected_effect`；与治理标准 Wiki 对齐产品语义，但不做标准级会议/需求链。
- **审计**：策略 CRUD 与激活/停用写入 `operation_logs`，`entity_type=strategy_policy`；管理台「配置日志」Tab 只读展示。
- **与 CAP-28 关系**：标准可关联 `policy_bundle` 字符串跳转策略列表；策略不反向 FK 标准 ID。

## DEC-20250604-001 治理链路 C 方案（标准→策略→队列→人审）
- **自上而下**：标准定义裁定依据与业务目标；策略配置机审规则与 `disposition.review_queue_key`；队列配置按 scene/bundle/状态匹配兜底；人审/申诉队列只承接策略命中（及可选 AI 预审/质检）后的内容。
- **标准不驱动机审**：标准正文不会自动改策略；机审展示「触发链路」（命中什么→触发什么），标准仅作**参考对照**挂在时间线对应步骤。
- **显式绑定**：标准头表增加 `bound_queue_keys`、`bound_scenes`（JSON 列表）；与既有 `policy_bundle` 共同构成 C 方案关联。审核页匹配时**显式绑定优先**，无显式绑定时才走启发式 fallback。
- **策略不反向 FK 标准 ID**：策略仍通过策略包字符串与标准软关联；标准页维护绑定，策略/队列页只读展示引用与缺口提示。

## DEC-20250604-002 治理意图与置信分流（目的→标准→策略→机审/人审）
- **意图来源**：所有治理意图源于业务**目的**；标准是对目的的总结与提炼（目标、条文、预期效果、绑定范围）。
- **配置顺序**：先定标准方向 → 再配词表/策略（标准引申出的**具体参数与命中约束**）→ 队列 → 可选模型槽位。
- **机审分流**：
  - **高置信直接处置**：策略 `action=block|pass|demote|fold|author_only` 等，规则/词表命中后机审结案，绝大多数内容在此结束。
  - **存疑送人审**：策略 `action=review`，或模型 `enforce` 合并为 review/block，或业务规则/阈值要求人工复核 → 写入 `review_queue_key` 进人审队列。
  - **模型 advisory**：仅写入 `model_hints`，不改变机审结论，供人审辅助判断。
- **人审**：对照显式绑定的**参考标准**裁定；标准不是机审命中项。
- **产品语义**：管理台 `admin/src/lib/governance-intent.ts` 为上述模型的统一文案来源。

## DEC-20250604-002 治理意图与置信分流（目的→标准→策略→机审→人审）
- **意图来源**：一切治理意图源于**业务目的**；**标准**是对目的的总结与提炼（目标、条文、预期效果、绑定范围）。
- **配置顺序**：先标准、后策略/词表/队列/模型（管理台导航与 App 接入步骤按此顺序引导）；策略字段是标准引申出的**具体参数与命中约束**，不是标准的副本。
- **机审职责**：策略激活后，机审对绝大多数内容做**高置信终裁**——与标准明显不符 → `block`（等直接处置）；明显可放行 → `pass`。
- **送人审条件**：**置信不足、边界 case、或策略显式 `review`** → 机审不做终裁，写入人审队列；审核员对照**参考标准**裁定（可查看模型 `advisory` 辅助，或 `enforce` 已参与的机审结论）。
- **标准与引擎边界**：标准不参与 `evaluate_content` 命中；标准绑定用于审核页/申诉页**参考标准**匹配与人机协同，不替代策略规则。
- **策略元数据**：`goal_summary` / `expected_effect` 可与标准目的对齐，便于链路展示与审计，不自动校验与标准 ID 一致。

## DEC-20250603-004 策略细粒度生效（CAP-33）
- **生效范围**：策略级 `scope.product_keys` / `scope.scenes` 留空表示不限；规则可再覆盖 `rule.scope`。产品 key 由提交内容的 `scene` 与 App `products[].scenes` 推导。
- **队列**：`disposition.review_queue_key` / `appeal_queue_key` 写入人审任务；未指定时仍走队列配置页的匹配规则。
- **模型**：`model_pipeline` 各槽位 `inherit|off|advisory|enforce`；`advisory` 仅写入 `model_hints` 不改变机审结论；`enforce` 可合并进治理决策。规则级 `disposition.qc_mode` 可覆盖质检行为。
- **与 CAP-30**：App 级模型 endpoint 为默认；策略级 `enforce/advisory` 在无 App 配置时仍可走离线标记逻辑。
