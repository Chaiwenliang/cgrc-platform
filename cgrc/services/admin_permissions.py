"""Granular admin permissions — CAP-15/16."""

from __future__ import annotations

from typing import Any

from cgrc.core.enums import AdminPermission, ReviewerRole

PERMISSION_CATALOG: list[dict[str, str]] = [
    {"key": AdminPermission.VIEW_DASHBOARD.value, "label": "查看业务看板", "group": "浏览"},
    {"key": AdminPermission.VIEW_CONTENT.value, "label": "查看内容明细", "group": "浏览"},
    {"key": AdminPermission.MANAGE_CONTENT.value, "label": "修正内容治理结论", "group": "浏览"},
    {"key": AdminPermission.VIEW_AUDIT_LOGS.value, "label": "查看操作日志", "group": "浏览"},
    {"key": AdminPermission.MANAGE_REVIEWS.value, "label": "人审（全部）", "group": "人审"},
    {"key": AdminPermission.CLAIM_REVIEWS.value, "label": "人审认领", "group": "人审"},
    {"key": AdminPermission.DECIDE_REVIEWS.value, "label": "人审裁定", "group": "人审"},
    {"key": AdminPermission.MANAGE_APPEALS.value, "label": "申诉（全部）", "group": "申诉"},
    {"key": AdminPermission.CLAIM_APPEALS.value, "label": "申诉认领", "group": "申诉"},
    {"key": AdminPermission.DECIDE_APPEALS.value, "label": "申诉裁定", "group": "申诉"},
    {"key": AdminPermission.MANAGE_STRATEGIES.value, "label": "策略编辑", "group": "策略"},
    {"key": AdminPermission.ACTIVATE_STRATEGIES.value, "label": "策略启停", "group": "策略"},
    {"key": AdminPermission.VIEW_STANDARDS.value, "label": "标准查询", "group": "标准"},
    {"key": AdminPermission.MANAGE_STANDARDS.value, "label": "标准管理", "group": "标准"},
    {"key": AdminPermission.USE_ASSISTANT.value, "label": "治理助手", "group": "浏览"},
    {"key": AdminPermission.MANAGE_QUEUES.value, "label": "队列配置", "group": "管理"},
    {"key": AdminPermission.MANAGE_APPS.value, "label": "App 录入/配置", "group": "管理"},
    {"key": AdminPermission.MANAGE_USERS.value, "label": "用户管理", "group": "管理"},
    {"key": AdminPermission.DELETE_APPS.value, "label": "删除 App", "group": "管理"},
]

ROLE_DEFAULT_PERMISSIONS: dict[str, list[str]] = {
    ReviewerRole.PLATFORM_ADMIN.value: [p.value for p in AdminPermission],
    ReviewerRole.APP_ADMIN.value: [
        AdminPermission.VIEW_DASHBOARD.value,
        AdminPermission.VIEW_CONTENT.value,
        AdminPermission.MANAGE_CONTENT.value,
        AdminPermission.VIEW_AUDIT_LOGS.value,
        AdminPermission.MANAGE_REVIEWS.value,
        AdminPermission.MANAGE_APPEALS.value,
        AdminPermission.MANAGE_STRATEGIES.value,
        AdminPermission.ACTIVATE_STRATEGIES.value,
        AdminPermission.VIEW_STANDARDS.value,
        AdminPermission.MANAGE_STANDARDS.value,
        AdminPermission.MANAGE_QUEUES.value,
        AdminPermission.MANAGE_APPS.value,
        AdminPermission.USE_ASSISTANT.value,
    ],
    ReviewerRole.SUPERVISOR.value: [
        AdminPermission.VIEW_DASHBOARD.value,
        AdminPermission.VIEW_CONTENT.value,
        AdminPermission.VIEW_AUDIT_LOGS.value,
        AdminPermission.MANAGE_REVIEWS.value,
        AdminPermission.MANAGE_APPEALS.value,
        AdminPermission.VIEW_STANDARDS.value,
        AdminPermission.USE_ASSISTANT.value,
    ],
    ReviewerRole.REVIEWER.value: [
        AdminPermission.CLAIM_REVIEWS.value,
        AdminPermission.DECIDE_REVIEWS.value,
        AdminPermission.CLAIM_APPEALS.value,
        AdminPermission.DECIDE_APPEALS.value,
        AdminPermission.USE_ASSISTANT.value,
    ],
}


def assert_app_readable(operator: dict[str, Any] | None, app_id: str) -> None:
    if not operator:
        raise PermissionError("operator required")
    if is_platform_admin(operator):
        return
    allowed = set(operator.get("app_ids") or [])
    if app_id in allowed:
        return
    raise PermissionError("no permission for this app")


def _expand_permissions(perms: set[str]) -> set[str]:
    expanded = set(perms)
    if AdminPermission.MANAGE_REVIEWS.value in expanded:
        expanded.add(AdminPermission.CLAIM_REVIEWS.value)
        expanded.add(AdminPermission.DECIDE_REVIEWS.value)
    if AdminPermission.MANAGE_APPEALS.value in expanded:
        expanded.add(AdminPermission.CLAIM_APPEALS.value)
        expanded.add(AdminPermission.DECIDE_APPEALS.value)
    if AdminPermission.MANAGE_STRATEGIES.value in expanded:
        expanded.add(AdminPermission.ACTIVATE_STRATEGIES.value)
    if AdminPermission.MANAGE_STANDARDS.value in expanded:
        expanded.add(AdminPermission.VIEW_STANDARDS.value)
    return expanded


def effective_permissions(operator: dict[str, Any] | None) -> set[str]:
    if not operator:
        return set()
    custom = operator.get("permissions")
    if custom:
        return _expand_permissions(set(custom))
    role = operator.get("role", ReviewerRole.REVIEWER.value)
    if role == "admin":
        app_ids = operator.get("app_ids") or []
        role = ReviewerRole.PLATFORM_ADMIN.value if not app_ids else ReviewerRole.APP_ADMIN.value
    return _expand_permissions(set(ROLE_DEFAULT_PERMISSIONS.get(role, [])))


def has_permission(operator: dict[str, Any] | None, perm: str) -> bool:
    return perm in effective_permissions(operator)


def can_work_reviews(operator: dict[str, Any] | None) -> bool:
    if has_permission(operator, AdminPermission.MANAGE_REVIEWS.value):
        return True
    perms = effective_permissions(operator)
    return (
        AdminPermission.CLAIM_REVIEWS.value in perms and AdminPermission.DECIDE_REVIEWS.value in perms
    )


def can_work_appeals(operator: dict[str, Any] | None) -> bool:
    if has_permission(operator, AdminPermission.MANAGE_APPEALS.value):
        return True
    perms = effective_permissions(operator)
    return (
        AdminPermission.CLAIM_APPEALS.value in perms and AdminPermission.DECIDE_APPEALS.value in perms
    )


def permission_flags(operator: dict[str, Any] | None) -> dict[str, bool]:
    perms = effective_permissions(operator)
    flags = {p.value: p.value in perms for p in AdminPermission}
    # 兼容管理台：审核员有认领+裁定时视为可管理人审/申诉
    if AdminPermission.CLAIM_REVIEWS.value in perms and AdminPermission.DECIDE_REVIEWS.value in perms:
        flags[AdminPermission.MANAGE_REVIEWS.value] = True
    if AdminPermission.CLAIM_APPEALS.value in perms and AdminPermission.DECIDE_APPEALS.value in perms:
        flags[AdminPermission.MANAGE_APPEALS.value] = True
    return flags


def is_platform_admin(operator: dict[str, Any] | None) -> bool:
    if not operator:
        return False
    role = operator.get("role")
    if role == "admin" and not (operator.get("app_ids") or []):
        return True
    return role == ReviewerRole.PLATFORM_ADMIN.value


def is_app_admin(operator: dict[str, Any] | None) -> bool:
    if not operator:
        return False
    role = operator.get("role")
    if role == "admin" and (operator.get("app_ids") or []):
        return True
    return role == ReviewerRole.APP_ADMIN.value


def can_manage_apps(operator: dict[str, Any] | None) -> bool:
    return has_permission(operator, AdminPermission.MANAGE_APPS.value)


def can_manage_users(operator: dict[str, Any] | None) -> bool:
    return has_permission(operator, AdminPermission.MANAGE_USERS.value)


def can_manage_content(operator: dict[str, Any] | None) -> bool:
    return has_permission(operator, AdminPermission.MANAGE_CONTENT.value)


def can_manage_reviewers(operator: dict[str, Any] | None) -> bool:
    return can_manage_users(operator)


def can_delete_apps(operator: dict[str, Any] | None) -> bool:
    return has_permission(operator, AdminPermission.DELETE_APPS.value)


def filter_apps_for_operator(apps: list[dict[str, Any]], operator: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not operator:
        return apps
    if is_platform_admin(operator):
        return apps
    allowed = set(operator.get("app_ids") or [])
    if allowed:
        return [a for a in apps if a["app_key"] in allowed]
    return []


def assert_app_writable(operator: dict[str, Any] | None, app_key: str, *, creating: bool = False) -> None:
    if not can_manage_apps(operator):
        raise PermissionError("manage_apps permission required")
    if is_platform_admin(operator):
        return
    allowed = set(operator.get("app_ids") or [])
    if creating and not allowed:
        return
    if app_key in allowed:
        return
    raise PermissionError("no permission for this app")


def allowed_scenes_for_app(app_record: dict[str, Any] | None) -> set[str] | None:
    if not app_record:
        return None
    products = app_record.get("products") or []
    if not products:
        return None
    scenes: set[str] = set()
    for product in products:
        if not product.get("enabled", True):
            continue
        for scene in product.get("scenes") or []:
            scenes.add(str(scene))
    return scenes or None
