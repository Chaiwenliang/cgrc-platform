from enum import StrEnum


class Scene(StrEnum):
    POST = "post"
    COMMENT = "comment"
    AD = "ad"


class PublicVisibility(StrEnum):
    HIDDEN = "hidden"
    UNDER_REVIEW = "under_review"
    VISIBLE = "visible"
    DEMOTED = "demoted"
    FOLDED = "folded"
    DELETED = "deleted"


class AuthorVisibility(StrEnum):
    VISIBLE = "visible"
    VISIBLE_WITH_PROMPT = "visible_with_prompt"
    DELETED = "deleted"


class ReviewStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    APPROVED = "approved"
    REJECTED = "rejected"
    ESCALATED = "escalated"


class GovernanceDecision(StrEnum):
    PASS = "pass"
    BLOCK = "block"
    REVIEW = "review"
    DEMOTE = "demote"
    FOLD = "fold"
    AUTHOR_ONLY = "author_only"


class PenaltyAction(StrEnum):
    WARN = "warn"
    MUTE = "mute"
    POST_BAN = "post_ban"
    LOGIN_BAN = "login_ban"
    AD_BAN = "ad_ban"
    RATE_LIMIT = "rate_limit"
    SHADOW_RESTRICT = "shadow_restrict"
    REVIEW_ESCALATE = "review_escalate"
    REGISTER_BLOCK = "register_block"


class PenaltyStatus(StrEnum):
    ACTIVE = "active"
    EXPIRED = "expired"
    REVOKED = "revoked"
    APPEALING = "appealing"


class AppealStatus(StrEnum):
    SUBMITTED = "submitted"
    MACHINE_REVIEWED = "machine_reviewed"
    PENDING_HUMAN = "pending_human"
    APPROVED = "approved"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class ExposureTier(StrEnum):
    L0_ZERO = "L0_zero"
    L1_COLD = "L1_cold"
    L2_NORMAL = "L2_normal"
    L_NEG_DEMOTE = "L_neg_demote"


class GovernanceStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class RegistrationDecision(StrEnum):
    ALLOW = "allow"
    BLOCK = "block"
    CHALLENGE = "challenge"


class AppealType(StrEnum):
    PENALTY = "penalty"
    CONTENT = "content"


class StrategyDomain(StrEnum):
    CONTENT = "content"
    ROUTING = "routing"
    REGISTER = "register"


class StrategyStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class AppIntegrationStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"


class ReviewerRole(StrEnum):
    PLATFORM_ADMIN = "platform_admin"
    APP_ADMIN = "app_admin"
    SUPERVISOR = "supervisor"
    REVIEWER = "reviewer"
    ADMIN = "admin"  # 兼容旧数据，运行时映射为 platform/app admin


class AdminPermission(StrEnum):
    VIEW_DASHBOARD = "view_dashboard"
    VIEW_CONTENT = "view_content"
    MANAGE_CONTENT = "manage_content"
    VIEW_AUDIT_LOGS = "view_audit_logs"
    MANAGE_REVIEWS = "manage_reviews"
    CLAIM_REVIEWS = "claim_reviews"
    DECIDE_REVIEWS = "decide_reviews"
    MANAGE_APPEALS = "manage_appeals"
    CLAIM_APPEALS = "claim_appeals"
    DECIDE_APPEALS = "decide_appeals"
    MANAGE_STRATEGIES = "manage_strategies"
    ACTIVATE_STRATEGIES = "activate_strategies"
    MANAGE_APPS = "manage_apps"
    MANAGE_USERS = "manage_users"
    MANAGE_QUEUES = "manage_queues"
    DELETE_APPS = "delete_apps"
    VIEW_STANDARDS = "view_standards"
    MANAGE_STANDARDS = "manage_standards"
    USE_ASSISTANT = "use_assistant"


class StandardDomain(StrEnum):
    """治理标准所属业务板块."""
    CONTENT_SAFETY = "content_safety"
    REVIEW_OPS = "review_ops"
    APPEAL_OPS = "appeal_ops"
    REGISTRATION = "registration"
    EXPOSURE = "exposure"
    USER_PENALTY = "user_penalty"
    PLATFORM_POLICY = "platform_policy"
    GENERAL = "general"


class StandardCategory(StrEnum):
    POLICY = "policy"
    PROCEDURE = "procedure"
    DEFINITION = "definition"
    CHECKLIST = "checklist"


class StandardStatus(StrEnum):
    DRAFT = "draft"
    PENDING_CONFIRM = "pending_confirm"
    ACTIVE = "active"
    DEPRECATED = "deprecated"


class StandardVersionStatus(StrEnum):
    DRAFT = "draft"
    PENDING_CONFIRM = "pending_confirm"
    ACTIVE = "active"
    SUPERSEDED = "superseded"


class ModelEndpointSlot(StrEnum):
    """LLM / model API slots — CAP-30."""

    CONTENT_PRE_REVIEW = "content_pre_review"
    CONTENT_QC = "content_qc"
    APPEAL_PRE_REVIEW = "appeal_pre_review"
    APPEAL_QC = "appeal_qc"
    ASSISTANT = "assistant"


class QueueKind(StrEnum):
    REVIEW = "review"
    APPEAL = "appeal"


class ReviewerAccountStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"


PENALTY_PRIORITY: dict[PenaltyAction, int] = {
    PenaltyAction.REGISTER_BLOCK: 0,
    PenaltyAction.LOGIN_BAN: 1,
    PenaltyAction.POST_BAN: 2,
    PenaltyAction.AD_BAN: 3,
    PenaltyAction.MUTE: 4,
    PenaltyAction.RATE_LIMIT: 5,
    PenaltyAction.SHADOW_RESTRICT: 6,
    PenaltyAction.REVIEW_ESCALATE: 7,
    PenaltyAction.WARN: 8,
}

DEFAULT_EXPOSURE_WEIGHT: dict[ExposureTier, float] = {
    ExposureTier.L0_ZERO: 0.0,
    ExposureTier.L1_COLD: 0.3,
    ExposureTier.L2_NORMAL: 1.0,
    ExposureTier.L_NEG_DEMOTE: 0.1,
}
