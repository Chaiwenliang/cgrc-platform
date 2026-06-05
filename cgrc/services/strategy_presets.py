"""Demo strategies for local testing — CAP-32 / CAP-33."""

from cgrc.services.strategy_schema import default_model_pipeline

_DEMO_MODEL = default_model_pipeline()
_DEMO_MODEL["content_pre_review"] = {"mode": "advisory", "attach_to_human": True}
_DEMO_MODEL["content_qc"] = {"mode": "model_advisory"}

DEMO_STRATEGIES: list[dict] = [
    {
        "name": "演示-违规词拦截",
        "domain": "content",
        "bundle": "default",
        "owner_name": "平台运营",
        "business_owner": "内容安全组",
        "goal_summary": "降低明显违规内容公开展示率",
        "expected_effect": "命中演示词时直接 block",
        "description": "CAP-33 演示：限定 post 场景 + 默认包",
        "config": {
            "schema_version": 2,
            "scope": {"product_keys": ["feed"], "scenes": ["post"]},
            "model_pipeline": _DEMO_MODEL,
            "rules": [
                {
                    "rule_id": "R-demo-block",
                    "priority": 5,
                    "priority_tier": "P1",
                    "conditions": {
                        "field": "content.text",
                        "cmp": "contains",
                        "value": "演示违规",
                    },
                    "action": "block",
                    "disposition": {
                        "review_queue_key": None,
                        "appeal_queue_key": "appeal_content",
                        "qc_mode": "inherit",
                    },
                }
            ],
        },
    },
    {
        "name": "演示-高风险送人审",
        "domain": "content",
        "bundle": "strict",
        "owner_name": "审核运营",
        "business_owner": "社区产品部",
        "goal_summary": "strict 包可疑内容送人审并带模型建议",
        "expected_effect": "进入 review_strict 队列，审核员可见预审建议",
        "description": "CAP-33 演示：review + 队列 + 模型预审建议",
        "config": {
            "schema_version": 2,
            "scope": {"product_keys": [], "scenes": []},
            "model_pipeline": {
                **_DEMO_MODEL,
                "content_pre_review": {"mode": "advisory", "attach_to_human": True},
                "content_qc": {"mode": "human"},
            },
            "rules": [
                {
                    "rule_id": "R-demo-review",
                    "priority": 10,
                    "priority_tier": "P2",
                    "conditions": {
                        "field": "content.text",
                        "cmp": "contains",
                        "value": "待人工",
                    },
                    "action": "review",
                    "disposition": {
                        "review_queue_key": "review_strict",
                        "appeal_queue_key": None,
                        "qc_mode": "human",
                    },
                }
            ],
        },
    },
    {
        "name": "演示-标签路由",
        "domain": "routing",
        "bundle": "default",
        "owner_name": "策略平台",
        "business_owner": "用户增长",
        "goal_summary": "高风险标签用户走 strict 策略包",
        "expected_effect": "high_risk 标签映射 strict",
        "description": "CAP-32 演示：routing 域",
        "config": {
            "tag_to_bundle": {
                "high_risk": "strict",
                "vip": "default",
            }
        },
    },
]
