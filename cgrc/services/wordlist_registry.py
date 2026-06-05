"""Runtime word list cache for policy evaluation — CAP-21."""

from __future__ import annotations

_cache: dict[str, dict[str, list[str]]] = {}


def set_wordlist(app_id: str, list_key: str, words: list[str]) -> None:
    _cache.setdefault(app_id, {})[list_key] = [w for w in words if w]


def remove_wordlist(app_id: str, list_key: str) -> None:
    bucket = _cache.get(app_id)
    if bucket:
        bucket.pop(list_key, None)


def clear_app(app_id: str) -> None:
    _cache.pop(app_id, None)


def reset_wordlist_registry() -> None:
    _cache.clear()


def get_words(app_id: str | None, list_key: str) -> list[str]:
    if not app_id:
        return []
    return list(_cache.get(app_id, {}).get(list_key, []))


def refresh_app(app_id: str, wordlists: dict[str, list[str]]) -> None:
    _cache[app_id] = {k: [w for w in v if w] for k, v in wordlists.items()}
