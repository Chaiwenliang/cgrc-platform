"""Platform admin ORM — app onboarding & reviewer accounts (CAP-15)."""

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from cgrc.core.enums import AppIntegrationStatus, ReviewerAccountStatus
from cgrc.db.session import Base


class ManagedApp(Base):
    __tablename__ = "managed_apps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    app_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default=AppIntegrationStatus.ACTIVE.value, nullable=False)
    products_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    integration_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    owner_reviewer_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (Index("ix_managed_app_status", "status"),)


class ReviewerAccount(Base):
    __tablename__ = "reviewer_accounts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    reviewer_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="reviewer")
    app_ids: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    permissions_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    queue_keys_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(32), default=ReviewerAccountStatus.ACTIVE.value, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (Index("ix_reviewer_account_status", "status"),)
