"""Demo queue presets for app_demo — CAP-16."""

from __future__ import annotations

DEMO_REVIEW_QUEUES: list[dict[str, object]] = [
    {
        "queue_key": "review_test_demo",
        "display_name": "测试队列",
        "queue_kind": "review",
        "description": "演示用：匹配 post 场景待审/进行中任务。提交含「suspect」的帖子即可产生任务。",
        "match_scenes": ["post"],
        "match_policy_bundles": [],
        "match_statuses": ["pending", "in_progress"],
        "priority": 1,
    },
    {
        "queue_key": "review_post_default",
        "display_name": "帖子默认人审",
        "queue_kind": "review",
        "description": "post 场景、default 策略包、待处理",
        "match_scenes": ["post"],
        "match_policy_bundles": ["default"],
        "match_statuses": ["pending", "in_progress"],
        "priority": 10,
    },
    {
        "queue_key": "review_comment",
        "display_name": "评论审核",
        "queue_kind": "review",
        "description": "comment 场景",
        "match_scenes": ["comment"],
        "match_policy_bundles": [],
        "match_statuses": ["pending", "in_progress"],
        "priority": 20,
    },
    {
        "queue_key": "review_strict",
        "display_name": "高风险 strict",
        "queue_kind": "review",
        "description": "strict 策略包命中",
        "match_scenes": [],
        "match_policy_bundles": ["strict"],
        "match_statuses": ["pending", "in_progress"],
        "priority": 5,
    },
]

DEMO_APPEAL_QUEUES: list[dict[str, object]] = [
    {
        "queue_key": "appeal_penalty",
        "display_name": "处罚申诉",
        "queue_kind": "appeal",
        "description": "处罚类申诉待人工",
        "match_scenes": ["penalty"],
        "match_policy_bundles": [],
        "match_statuses": ["pending_human"],
        "priority": 10,
    },
    {
        "queue_key": "appeal_content",
        "display_name": "内容申诉",
        "queue_kind": "appeal",
        "description": "内容类申诉",
        "match_scenes": ["content"],
        "match_policy_bundles": [],
        "match_statuses": ["pending_human"],
        "priority": 20,
    },
]
