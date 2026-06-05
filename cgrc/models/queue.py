"""Review / appeal queue configuration — CAP-16."""

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from cgrc.db.session import Base


class QueueConfig(Base):
    __tablename__ = "queue_configs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    app_id: Mapped[str] = mapped_column(String(64), nullable=False)
    queue_key: Mapped[str] = mapped_column(String(64), nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    queue_kind: Mapped[str] = mapped_column(String(16), nullable=False)  # review | appeal
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    match_scenes_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    match_policy_bundles_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    match_statuses_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    priority: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_queue_app_kind", "app_id", "queue_kind"),
        Index("uq_queue_app_key", "app_id", "queue_key", unique=True),
    )
