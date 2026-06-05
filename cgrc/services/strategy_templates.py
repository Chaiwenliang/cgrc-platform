"""Strategy configuration templates — CAP-16."""

from __future__ import annotations

from cgrc.core.enums import StrategyDomain

STRATEGY_TEMPLATES: list[dict[str, object]] = [
    {
        "template_key": "content_keyword_block",
        "domain": StrategyDomain.CONTENT.value,
        "name": "关键词拦截",
        "description": "命中关键词直接 block",
        "config": {
            "rules": [
                {
                    "rule_id": "kw-block-1",
                    "priority": 10,
                    "conditions": {"field": "content.text", "cmp": "contains", "value": "spam"},
                    "action": "block",
                }
            ]
        },
    },
    {
        "template_key": "content_wordlist_block",
        "domain": StrategyDomain.CONTENT.value,
        "name": "词表拦截",
        "description": "引用 block_words 词表拦截",
        "config": {
            "rules": [
                {
                    "rule_id": "wl-block-1",
                    "priority": 10,
                    "conditions": {"field": "content.text", "cmp": "contains_wordlist", "value": "block_words"},
                    "action": "block",
                }
            ]
        },
    },
    {
        "template_key": "content_keyword_review",
        "domain": StrategyDomain.CONTENT.value,
        "name": "关键词送人审",
        "description": "可疑词进入人审队列",
        "config": {
            "rules": [
                {
                    "rule_id": "kw-review-1",
                    "priority": 20,
                    "conditions": {"field": "content.text", "cmp": "contains", "value": "suspect"},
                    "action": "review",
                }
            ]
        },
    },
    {
        "template_key": "content_wordlist_review",
        "domain": StrategyDomain.CONTENT.value,
        "name": "词表送人审",
        "description": "引用 review_words 词表送人审",
        "config": {
            "rules": [
                {
                    "rule_id": "wl-review-1",
                    "priority": 20,
                    "conditions": {"field": "content.text", "cmp": "contains_wordlist", "value": "review_words"},
                    "action": "review",
                }
            ]
        },
    },
    {
        "template_key": "content_composite",
        "domain": StrategyDomain.CONTENT.value,
        "name": "组合规则（多条件）",
        "description": "多规则按 priority 命中",
        "config": {
            "rules": [
                {
                    "rule_id": "composite-1",
                    "priority": 5,
                    "conditions": {"field": "content.text", "cmp": "contains", "value": "违规"},
                    "action": "block",
                },
                {
                    "rule_id": "composite-2",
                    "priority": 15,
                    "conditions": {"field": "content.text", "cmp": "contains", "value": "review_me"},
                    "action": "review",
                },
            ]
        },
    },
    {
        "template_key": "routing_tag_strict",
        "domain": StrategyDomain.ROUTING.value,
        "name": "高风险标签走 strict",
        "description": "用户标签映射策略包",
        "config": {
            "tag_to_bundle": {"high_risk": "strict", "vip": "lenient"},
            "default_bundle": "default",
        },
    },
    {
        "template_key": "register_block_region",
        "domain": StrategyDomain.REGISTER.value,
        "name": "注册拦截",
        "description": "注册风控规则",
        "config": {
            "rules": [
                {
                    "rule_id": "reg-block-1",
                    "priority": 1,
                    "conditions": {"field": "ip_country", "cmp": "in", "value": ["XX"]},
                    "action": "block",
                }
            ]
        },
    },
]

DISPOSAL_ACTIONS: list[dict[str, str]] = [
    {"key": "pass", "label": "通过", "applies_to": "content"},
    {"key": "block", "label": "拦截/隐藏", "applies_to": "content"},
    {"key": "review", "label": "送人审", "applies_to": "content"},
    {"key": "demote", "label": "下沉降权", "applies_to": "content"},
    {"key": "fold", "label": "折叠", "applies_to": "content"},
    {"key": "author_only", "label": "仅自见", "applies_to": "content"},
    {"key": "mute", "label": "禁言", "applies_to": "user"},
    {"key": "post_ban", "label": "禁发帖", "applies_to": "user"},
    {"key": "login_ban", "label": "封禁登录", "applies_to": "user"},
    {"key": "shadow_restrict", "label": "影子限流", "applies_to": "user"},
]

STRATEGY_BUILDER_OPTIONS: dict[str, object] = {
    "match_fields": [{"key": "content.text", "label": "正文"}],
    "match_sources": [
        {"key": "keywords", "label": "手动关键词"},
        {"key": "wordlist", "label": "引用词表"},
    ],
    "content_actions": [
        {"key": "block", "label": "拦截隐藏", "supports_notify": True, "hint": "公众不可见"},
        {"key": "review", "label": "送人审", "supports_notify": True, "hint": "进入人审队列"},
        {"key": "demote", "label": "下沉降权", "supports_notify": True, "hint": "降曝光 tier"},
        {"key": "fold", "label": "折叠", "supports_notify": True, "hint": "信息流折叠展示"},
        {"key": "author_only", "label": "仅自见", "supports_notify": True, "hint": "仅作者可见"},
        {"key": "pass", "label": "标记通过", "supports_notify": False, "hint": "记录命中但不限制"},
    ],
    "priority_tiers": [
        {"tier": "P0", "label": "P0 最高", "priority": 1, "hint": "安全/合规红线"},
        {"tier": "P1", "label": "P1 高", "priority": 10, "hint": "高风险拦截"},
        {"tier": "P2", "label": "P2 中", "priority": 50, "hint": "常规策略"},
        {"tier": "P3", "label": "P3 低", "priority": 100, "hint": "观察/兜底"},
    ],
    "threshold_fields": [
        {"key": "likes_threshold", "label": "点赞数 ≥", "field": "metrics.likes"},
        {"key": "reports_threshold", "label": "举报数 ≥", "field": "metrics.reports"},
    ],
    "notify_templates": [
        {"key": "disposition_block", "label": "拦截通知"},
        {"key": "disposition_review", "label": "送人审通知"},
        {"key": "disposition_demote", "label": "下沉通知"},
        {"key": "disposition_fold", "label": "折叠通知"},
        {"key": "disposition_author_only", "label": "仅自见通知"},
    ],
}
