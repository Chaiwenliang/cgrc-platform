"""ORM models."""

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from cgrc.core.enums import GovernanceStatus
from cgrc.db.session import Base


class ContentItem(Base):
    __tablename__ = "content_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    app_id: Mapped[str] = mapped_column(String(64), nullable=False)
    scene: Mapped[str] = mapped_column(String(32), nullable=False)
    biz_content_id: Mapped[str] = mapped_column(String(128), nullable=False)
    author_user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    public_visibility: Mapped[str] = mapped_column(String(32), nullable=False)
    author_visibility: Mapped[str] = mapped_column(String(32), nullable=False)
    trace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    governance_status: Mapped[str] = mapped_column(
        String(32), default=GovernanceStatus.PENDING.value, nullable=False
    )
    governance_decision: Mapped[str | None] = mapped_column(String(32), nullable=True)
    hit_rule_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    policy_bundle: Mapped[str | None] = mapped_column(String(32), nullable=True)
    exposure_tier: Mapped[str | None] = mapped_column(String(32), nullable=True)
    exposure_weight: Mapped[float | None] = mapped_column(nullable=True)
    metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("uq_content_app_scene_biz", "app_id", "scene", "biz_content_id", unique=True),
    )


class SystemSetting(Base):
    """Runtime settings; future Admin UI writes here for DB/Redis connection."""

    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    updated_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
