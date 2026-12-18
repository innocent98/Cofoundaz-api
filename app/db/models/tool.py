"""The Tools directory (design 2026-12-18, D-TOOL-1..7): a free, staff-curated list of tools a
startup needs. Platform data, not tenant data: no `startup_id` on a tool, and every signed-in user
reads the same list.

`tool_clicks` counts Visit and Connect clicks. Staff see counts only, never who clicked.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin
from app.db.models.enums import ToolCategory, ToolClickKind, ToolPrice


class Tool(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "tools"
    __table_args__ = (
        # Names are unique ignoring case ("GitHub" and "github" are one tool).
        Index("uq_tools_name_lower", func.lower(text("name")), unique=True),
        Index("ix_tools_listing", "active", "featured", "sort_order"),
    )

    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    one_liner: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[ToolCategory] = mapped_column(
        Enum(ToolCategory, native_enum=False, length=30), nullable=False
    )
    price: Mapped[ToolPrice] = mapped_column(
        Enum(ToolPrice, native_enum=False, length=20), nullable=False
    )
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    featured: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    # A plain line staff type ("by Beyric"). Never "built by Cofoundaz" (D-TOOL-4).
    maker: Mapped[str | None] = mapped_column(String(60), nullable=True)
    # Chosen from a fixed allow-list (D-TOOL-7), never free text.
    connect_route: Mapped[str | None] = mapped_column(String(100), nullable=True)
    earns_commission: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class ToolClick(UUIDMixin, Base):
    __tablename__ = "tool_clicks"
    __table_args__ = (Index("ix_tool_clicks_tool_at", "tool_id", "at"),)

    tool_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("tools.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    startup_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("startups.id", ondelete="SET NULL"), nullable=True
    )
    kind: Mapped[ToolClickKind] = mapped_column(
        Enum(ToolClickKind, native_enum=False, length=10), nullable=False
    )
    at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
