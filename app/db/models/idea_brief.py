"""Idea Brief (Idea Clarity, API slice A): the workspace's living, versioned description of the
idea in six areas. Design: FE `docs/superpowers/specs/2026-12-02-idea-clarity-design.md`."""

import datetime
import uuid
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin


class IdeaBrief(UUIDMixin, TimestampMixin, Base):
    """One per workspace. `areas` is keyed by the area registry (`services/idea_brief/areas.py`):
    `{key: {text, level, hint, source, updated_by_id, updated_at, checked_at, coach_written_at,
    suggested_text, suggested_at}}`. `clear_count` is derived on every write so the dashboard and
    the Validation overview can read it cheaply."""

    __tablename__ = "idea_briefs"

    startup_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("startups.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    areas: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    # <= 5 {statement, risk}; the coach proposes them in slice B, a person may edit them now.
    assumptions: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    clear_count: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="0")
    # D-IDEA-7: coach tokens already taken from the one-off free allowance (never above it).
    coach_free_tokens_used: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0", default=0
    )
    first_all_clear_at: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # D-IDEA-6 (slice C): "Move to the Validation stage?" -- pending | accepted | dismissed; null
    # until the brief first clears while the stage is `idea`. Asked once, never again.
    stage_suggestion: Mapped[str | None] = mapped_column(String(12), nullable=True)
    stage_suggestion_resolved_at: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    updated_by_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_by = relationship("User", foreign_keys=[updated_by_id], lazy="select")

    __table_args__ = (
        CheckConstraint(
            "stage_suggestion IS NULL OR stage_suggestion IN ('pending', 'accepted', 'dismissed')",
            name="stage_suggestion",  # ck_idea_briefs_stage_suggestion by the naming convention
        ),
    )


class IdeaBriefVersion(UUIDMixin, Base):
    """A snapshot of the brief after one write (the D-BB-1 pattern). Capped by the service."""

    __tablename__ = "idea_brief_versions"

    brief_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("idea_briefs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    areas: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    assumptions: Mapped[list[Any]] = mapped_column(JSONB, nullable=False)
    # onboarding | founder | team_member | coach | recheck | restore
    actor_kind: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor = relationship("User", foreign_keys=[actor_user_id], lazy="select")
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (UniqueConstraint("brief_id", "version", name="uq_idea_brief_version"),)
