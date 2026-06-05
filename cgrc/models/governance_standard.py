"""Governance standard wiki ORM — CAP-28."""

from datetime import date, datetime
from typing import Any

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from cgrc.db.session import Base


class GovernanceStandard(Base):
    __tablename__ = "governance_standards"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    app_id: Mapped[str] = mapped_column(String(64), nullable=False)
    standard_key: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    domain: Mapped[str] = mapped_column(String(32), nullable=False, default="general")
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="policy")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    owner_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    owner_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    business_owner: Mapped[str | None] = mapped_column(String(128), nullable=True)
    business_contacts_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    policy_bundle: Mapped[str | None] = mapped_column(String(64), nullable=True)
    successor_standard_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    related_modules_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    bound_queue_keys_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    bound_scenes_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    tags_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    next_review_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    current_version_no: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (Index("ix_gov_std_app_key", "app_id", "standard_key", unique=True),)


class GovernanceStandardVersion(Base):
    __tablename__ = "governance_standard_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    standard_id: Mapped[str] = mapped_column(String(36), ForeignKey("governance_standards.id"), nullable=False)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    version_label: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    change_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    rule_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    requirement_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    expected_effect: Mapped[str | None] = mapped_column(Text, nullable=True)
    actual_effect_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    meetings_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    requirements_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    confirmed_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (Index("ix_gov_std_ver", "standard_id", "version_no", unique=True),)
