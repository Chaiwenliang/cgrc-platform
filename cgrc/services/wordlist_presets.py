"""Demo word list presets — CAP-21."""

from __future__ import annotations

DEMO_WORDLISTS: list[dict[str, object]] = [
    {
        "list_key": "block_words",
        "display_name": "拦截词表",
        "description": "命中后直接 block",
        "words": ["spam", "违规", "blockedword"],
    },
    {
        "list_key": "review_words",
        "display_name": "送人审词表",
        "description": "命中后进入人审",
        "words": ["suspect", "可疑", "review_me"],
    },
]
