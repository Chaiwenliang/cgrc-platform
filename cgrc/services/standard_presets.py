"""Demo governance standards — CAP-28."""

DEMO_STANDARDS: list[dict] = [
    {
        "standard_key": "content_block_norm",
        "title": "违规内容拦截标准",
        "domain": "content_safety",
        "category": "policy",
        "owner_name": "张敏",
        "business_owner": "社区产品部",
        "business_contacts": ["产品-王明", "法务-李静"],
        "policy_bundle": "default",
        "bound_scenes": ["post", "comment"],
        "related_modules": ["strategies", "wordlists", "content"],
        "tags": ["拦截", "机审", "block"],
        "next_review_date": "2025-12-01",
        "version_label": "v1.0",
        "change_summary": "首版：明确 block/review 边界与词库引用要求",
        "rule_content": (
            "1. 命中 block 词库 → 直接 block，公众不可见\n"
            "2. 命中 review 词库 → 送人审，默认 self_only\n"
            "3. 高曝光 tier A 内容 escalation 至 strict bundle\n"
            "4. 重复违规用户叠加 review_escalate 处罚"
        ),
        "requirement_summary": "降低明显违规内容公开展示率；送人审 SLA ≤ 4h",
        "expected_effect": "block 命中率提升；误伤率 ≤ 0.5%",
        "effective_from": "2025-06-01",
        "auto_activate": True,
        "meetings": [
            {
                "title": "内容安全标准评审会",
                "held_at": "2025-05-28T14:00:00+00:00",
                "attendees": ["产品", "法务", "审核", "研发"],
                "minutes_link": "https://example.com/minutes/cs-20250528",
                "minutes_excerpt": "确认 block 词库与 strict 路由规则，6/1 生效",
                "confirmed_by": "platform-admin",
            }
        ],
        "requirements": [
            {
                "ref_code": "REQ-CS-001",
                "title": "明显违规公开展示率",
                "description": "上线后 30 天内明显违规公开展示率下降",
                "effect_metric": "违规曝光占比",
                "effect_target": "较基线下降 20%",
                "effect_actual": "首月下降 12%",
                "verification_method": "看板 by_decision=block 占比 + 抽检",
                "status": "tracking",
            },
            {
                "ref_code": "REQ-CS-002",
                "title": "误伤申诉率",
                "description": "block 后用户申诉且人工改判 pass 的比例",
                "effect_metric": "误伤申诉率",
                "effect_target": "≤ 0.5%",
                "verification_method": "申诉队列 + 人工复核抽样",
                "status": "draft",
            },
        ],
    },
    {
        "standard_key": "review_sla",
        "title": "人审队列 SLA 与认领规范",
        "domain": "review_ops",
        "category": "procedure",
        "owner_name": "刘审核",
        "business_owner": "审核运营中心",
        "business_contacts": ["运营-赵强", "QA-孙丽"],
        "policy_bundle": "default",
        "bound_queue_keys": ["review_comment", "review_default"],
        "bound_scenes": ["comment", "post"],
        "related_modules": ["queues", "reviews"],
        "tags": ["人审", "SLA", "队列"],
        "next_review_date": "2025-09-01",
        "version_label": "v1.0",
        "change_summary": "首版：待认领/待裁口径与队列优先级",
        "rule_content": (
            "1. 待认领任务 2h 内需被认领\n"
            "2. 已认领待裁 4h 内结案\n"
            "3. 高风险队列 priority ≤ 10\n"
            "4. 超时任务自动升级至主管队列 review_strict"
        ),
        "requirement_summary": "保障送人审用户体验，控制积压",
        "expected_effect": "待审积压下降；超时率 < 5%",
        "effective_from": "2025-06-01",
        "auto_activate": True,
        "meetings": [
            {
                "title": "人审 SLA 对齐会",
                "held_at": "2025-05-20T10:00:00+00:00",
                "attendees": ["审核", "产品", "研发"],
                "minutes_excerpt": "统一待认领/待裁统计口径，与看板 CAP-27 一致",
                "confirmed_by": "platform-admin",
            }
        ],
        "requirements": [
            {
                "ref_code": "REQ-RV-001",
                "title": "待审超时率",
                "effect_metric": "超 4h 未裁比例",
                "effect_target": "< 5%",
                "verification_method": "人审队列概览 + 审计日志",
                "status": "tracking",
            }
        ],
    },
    {
        "standard_key": "review_decision",
        "title": "社区内容人审判定标准",
        "domain": "review_ops",
        "category": "policy",
        "owner_name": "刘审核",
        "business_owner": "审核运营中心",
        "policy_bundle": "default",
        "bound_queue_keys": ["review_comment", "review_default"],
        "bound_scenes": ["comment", "post"],
        "related_modules": ["reviews", "strategies", "queues"],
        "tags": ["人审", "通过", "驳回"],
        "version_label": "v1.0",
        "change_summary": "首版：评论/帖文送人审后的通过驳回依据",
        "rule_content": (
            "## 适用范围\n"
            "scene=comment 或 post，由 default 策略包送人审的内容。\n\n"
            "## 通过标准\n"
            "无明确违规；疑似误伤且内容价值明确；边界案例经备注说明。\n\n"
            "## 驳回标准\n"
            "命中暴力/色情/导流等明确违规；须选择理由并填写备注。"
        ),
        "requirement_summary": "同人同案，审核结论可解释、可追溯",
        "expected_effect": "驳回复核改判率 ≤ 5%",
        "effective_from": "2025-06-01",
        "auto_activate": True,
        "meetings": [],
        "requirements": [],
    },
    {
        "standard_key": "appeal_handling",
        "title": "申诉处理与机审路由标准",
        "domain": "appeal_ops",
        "category": "procedure",
        "owner_name": "陈申诉",
        "business_owner": "用户信任部",
        "business_contacts": ["客服-周婷"],
        "policy_bundle": "default",
        "bound_queue_keys": ["appeal_penalty", "appeal_content"],
        "related_modules": ["appeals", "queues", "penalties"],
        "tags": ["申诉", "机审", "人工裁"],
        "version_label": "v1.0",
        "change_summary": "首版：机审驳回 vs 待人审口径",
        "rule_content": (
            "1. machine_route=auto_reject 计入机审驳回，不进待处理\n"
            "2. pending_human 区分待认领/已认领待裁\n"
            "3. 处罚类申诉路由 appeal_penalty 队列\n"
            "4. 内容类申诉路由 appeal_content 队列"
        ),
        "requirement_summary": "申诉 48h 内首次响应",
        "expected_effect": "申诉积压 < 200；用户满意度 ≥ 4.2",
        "effective_from": "2025-06-15",
        "auto_activate": True,
        "meetings": [
            {
                "title": "申诉流程评审",
                "held_at": "2025-06-10T15:00:00+00:00",
                "attendees": ["客服", "法务", "审核"],
                "minutes_excerpt": "确认机审驳回不计入待处理，与 CAP-26 一致",
                "confirmed_by": "platform-admin",
            }
        ],
        "requirements": [
            {
                "ref_code": "REQ-AP-001",
                "title": "首次响应时效",
                "effect_metric": "申诉创建至首次人工触达",
                "effect_target": "≤ 48h",
                "status": "tracking",
            }
        ],
    },
    {
        "standard_key": "register_risk_control",
        "title": "注册风控与常规范式",
        "domain": "registration",
        "category": "policy",
        "owner_name": "吴风控",
        "business_owner": "增长部",
        "policy_bundle": "default",
        "related_modules": ["strategies", "registrations"],
        "tags": ["注册", "default", "strict"],
        "version_label": "v1.0",
        "change_summary": "DEC-20250601：新用户 default，高风险标签 strict",
        "rule_content": (
            "1. 无标签新用户 → default bundle\n"
            "2. high_risk 标签 → strict bundle，注册事件送人审\n"
            "3. register_block 处罚拦截注册提交"
        ),
        "requirement_summary": "打击批量注册与黑产",
        "expected_effect": "恶意注册率下降 30%",
        "effective_from": "2025-06-01",
        "auto_activate": True,
        "meetings": [],
        "requirements": [
            {
                "ref_code": "REQ-RG-001",
                "title": "恶意注册识别率",
                "effect_metric": "register block 占比",
                "effect_target": "黑产样本召回 ≥ 85%",
                "status": "verified",
            }
        ],
    },
    {
        "standard_key": "exposure_tier_policy",
        "title": "曝光层级与降权标准",
        "domain": "exposure",
        "category": "policy",
        "owner_name": "郑曝光",
        "business_owner": "推荐算法组",
        "policy_bundle": "strict",
        "related_modules": ["strategies", "content", "metrics"],
        "tags": ["曝光", "tier", "降权"],
        "version_label": "v1.0",
        "change_summary": "首版：tier A/B/C 定义与降权触发条件",
        "rule_content": (
            "tier A：全量推荐池\n"
            "tier B：限制冷启动曝光\n"
            "tier C：仅作者可见\n"
            "block/review 未完结内容最高 tier C"
        ),
        "requirement_summary": "风险内容不得获得高曝光",
        "expected_effect": "高风险内容 tier A 占比 < 0.1%",
        "meetings": [
            {
                "title": "曝光策略对齐",
                "held_at": "2025-05-15T11:00:00+00:00",
                "attendees": ["推荐", "安全", "产品"],
                "minutes_excerpt": "tier 与 governance_status 联动确认",
                "confirmed_by": "platform-admin",
            }
        ],
        "requirements": [],
    },
    {
        "standard_key": "penalty_ladder",
        "title": "用户处罚阶梯与申诉权利",
        "domain": "user_penalty",
        "category": "definition",
        "owner_name": "钱合规",
        "business_owner": "法务合规部",
        "related_modules": ["penalties", "appeals", "users"],
        "tags": ["处罚", "mute", "ban"],
        "version_label": "v1.0",
        "change_summary": "定义 warn → mute → post_ban → login_ban 阶梯",
        "rule_content": (
            "1. warn：站内信提醒，不限制功能\n"
            "2. mute：禁言 7/30 天\n"
            "3. post_ban：禁止发帖\n"
            "4. login_ban：禁止登录，需申诉复核"
        ),
        "requirement_summary": "处罚与申诉权利对等告知",
        "expected_effect": "重复违规率下降；申诉改判有据可依",
        "meetings": [],
        "requirements": [
            {
                "ref_code": "REQ-PN-001",
                "title": "处罚告知覆盖率",
                "effect_metric": "处罚下发含原因与申诉入口",
                "effect_target": "100%",
                "status": "verified",
            }
        ],
    },
    {
        "standard_key": "platform_community_guideline",
        "title": "平台社区公约（对外版）",
        "domain": "platform_policy",
        "category": "policy",
        "owner_name": "林政策",
        "business_owner": "公共事务部",
        "business_contacts": ["PR-何欣"],
        "related_modules": ["content", "strategies"],
        "tags": ["公约", "对外", "合规"],
        "version_label": "v2.0",
        "change_summary": "v2：补充 AI 生成内容标识要求",
        "rule_content": (
            "禁止：违法信息、骚扰、欺诈、未授权 AI 深度伪造\n"
            "鼓励：原创、真实身份、友善互动\n"
            "AI 内容需标注，否则按误导信息处理"
        ),
        "requirement_summary": "对外文本与对内执行标准一致",
        "expected_effect": "监管抽检零重大项",
        "effective_from": "2025-07-01",
        "auto_activate": True,
        "meetings": [
            {
                "title": "社区公约 v2 发布会前评审",
                "held_at": "2025-06-25T09:00:00+00:00",
                "attendees": ["公关", "法务", "产品", "安全"],
                "minutes_excerpt": "AI 标识条款获法务书面确认",
                "confirmed_by": "platform-admin",
            }
        ],
        "requirements": [],
    },
    {
        "standard_key": "wordlist_maintain_checklist",
        "title": "词库维护检查清单",
        "domain": "content_safety",
        "category": "checklist",
        "owner_name": "张敏",
        "business_owner": "社区产品部",
        "related_modules": ["wordlists", "strategies"],
        "tags": ["词库", "维护", "checklist"],
        "version_label": "v1.0",
        "change_summary": "首版：季度复审检查项",
        "rule_content": (
            "[ ] 过期词条清理\n"
            "[ ] 策略引用词库 enabled 状态核对\n"
            "[ ] 误伤样本回流 review 词库\n"
            "[ ] 新风险类型词条评审入库"
        ),
        "requirement_summary": "词库与策略引用不失真",
        "expected_effect": "词库 enabled 率 ≥ 95%；零孤儿词库",
        "meetings": [],
        "requirements": [
            {
                "ref_code": "REQ-WL-001",
                "title": "策略引用覆盖率",
                "effect_metric": "被策略引用的词库占比",
                "effect_target": "≥ 80%",
                "status": "draft",
            }
        ],
    },
    {
        "standard_key": "strict_bundle_escalation",
        "title": "Strict 策略包升级触发条件（草案）",
        "domain": "content_safety",
        "category": "policy",
        "owner_name": "张敏",
        "business_owner": "社区产品部",
        "policy_bundle": "strict",
        "related_modules": ["strategies", "users"],
        "tags": ["strict", "路由", "草案"],
        "version_label": "v0.9-draft",
        "change_summary": "草案：待 Q3 评审后生效",
        "rule_content": (
            "触发 strict 的条件（草案）：\n"
            "1. 用户标签 high_risk\n"
            "2. 30 天内 3 次 block\n"
            "3. 监管专项名单"
        ),
        "requirement_summary": "严控误升级，需业务确认",
        "expected_effect": "strict 覆盖人群精准，误升级申诉 < 1%",
        "meetings": [
            {
                "title": "Strict 升级规则预审",
                "held_at": "2025-06-28T16:00:00+00:00",
                "attendees": ["产品", "风控", "法务"],
                "minutes_excerpt": "暂缓生效，待补充误升级申诉数据",
                "confirmed_by": "platform-admin",
            }
        ],
        "requirements": [],
    },
]
