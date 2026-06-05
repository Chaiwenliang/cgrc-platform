"""Human review queue ORM — CAP-09."""

from datetime import datetime

from typing import Any

from sqlalchemy import DateTime, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from cgrc.core.enums import ReviewStatus
from cgrc.db.session import Base


class ContentReview(Base):
    __tablename__ = "content_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    content_id: Mapped[str] = mapped_column(String(36), nullable=False)
    app_id: Mapped[str] = mapped_column(String(64), nullable=False)
    scene: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default=ReviewStatus.PENDING.value, nullable=False)
    hit_rule_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    policy_bundle: Mapped[str | None] = mapped_column(String(32), nullable=True)
    queue_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    model_hints_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    assignee_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_review_app_status", "app_id", "status"),
        Index("ix_review_content", "content_id"),
    )
