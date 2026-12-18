"""Tools directory: tools, tool_clicks, and the five seed tools

Revision ID: 0119_tools
Revises: 0118_finance_imports
Create Date: 2026-12-18

Tools directory, slice API A (design `2026-12-18-tools-directory-design.md`, sections 3 and 4):

  - tools: the staff-curated list (platform data, no workspace); names unique ignoring case
  - tool_clicks: one row per Visit or Connect click; staff see counts only
  - the five seed tools from section 3. Luran AI and Beyric Note Taker are Featured with the maker
    line "by Beyric" (D-TOOL-4: never "built by Cofoundaz"); Paystack and Flutterwave get Connect
    to /finance/integrations (D-TOOL-7). Staff can change all of it after launch.

The downgrade drops both tables, which removes the seed rows and every click with them.
"""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "0119_tools"
down_revision = "0118_finance_imports"
branch_labels = None
depends_on = None

_CATEGORIES = (
    "accounting_finance",
    "payments",
    "banking",
    "code_development",
    "design",
    "marketing",
    "sales_crm",
    "customer_support",
    "meetings_notes",
    "productivity",
    "legal_compliance",
    "hr_payroll",
    "hosting_cloud",
    "ai",
)

_SEED = [
    {
        "slug": "luran-ai",
        "name": "Luran AI",
        "one_liner": "AI customer support agent that answers your customers on WhatsApp and web chat.",
        "category": "customer_support",
        "price": "paid",
        "url": "https://www.luranai.com",
        "featured": True,
        "maker": "by Beyric",
        "connect_route": None,
        "sort_order": 0,
    },
    {
        "slug": "beyric-note-taker",
        "name": "Beyric Note Taker",
        "one_liner": "Joins your Google Meet and Zoom calls and writes clear notes.",
        "category": "meetings_notes",
        "price": "paid",
        "url": "https://notes.beyrictech.com",
        "featured": True,
        "maker": "by Beyric",
        "connect_route": None,
        "sort_order": 1,
    },
    {
        "slug": "github",
        "name": "GitHub",
        "one_liner": "Host your code, review changes and run your builds in one place.",
        "category": "code_development",
        "price": "free_plan",
        "url": "https://github.com",
        "featured": False,
        "maker": None,
        "connect_route": None,
        "sort_order": 2,
    },
    {
        "slug": "paystack",
        "name": "Paystack",
        "one_liner": "Accept card, bank transfer and USSD payments, priced per transaction.",
        "category": "payments",
        "price": "paid",
        "url": "https://paystack.com",
        "featured": False,
        "maker": None,
        "connect_route": "/finance/integrations",
        "sort_order": 3,
    },
    {
        "slug": "flutterwave",
        "name": "Flutterwave",
        "one_liner": "Accept and send payments across Africa, priced per transaction.",
        "category": "payments",
        "price": "paid",
        "url": "https://flutterwave.com",
        "featured": False,
        "maker": None,
        "connect_route": "/finance/integrations",
        "sort_order": 4,
    },
]


def upgrade() -> None:
    tools = op.create_table(
        "tools",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("slug", sa.String(80), nullable=False, unique=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("one_liner", sa.String(160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "category",
            sa.Enum(*_CATEGORIES, name="toolcategory", native_enum=False, length=30),
            nullable=False,
        ),
        sa.Column(
            "price",
            sa.Enum("free", "free_plan", "paid", name="toolprice", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("url", sa.String(500), nullable=False),
        sa.Column("logo_url", sa.String(500), nullable=True),
        sa.Column("featured", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("maker", sa.String(60), nullable=True),
        sa.Column("connect_route", sa.String(100), nullable=True),
        sa.Column(
            "earns_commission", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("uq_tools_name_lower", "tools", [sa.text("lower(name)")], unique=True)
    op.create_index("ix_tools_listing", "tools", ["active", "featured", "sort_order"])

    op.create_table(
        "tool_clicks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tool_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tools.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "startup_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("startups.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "kind",
            sa.Enum("visit", "connect", name="toolclickkind", native_enum=False, length=10),
            nullable=False,
        ),
        sa.Column("at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_tool_clicks_tool_at", "tool_clicks", ["tool_id", "at"])

    op.bulk_insert(
        tools,
        [
            {
                **row,
                "id": uuid.uuid4(),
                "description": None,
                "earns_commission": False,
                "active": True,
            }
            for row in _SEED
        ],
    )


def downgrade() -> None:
    op.drop_index("ix_tool_clicks_tool_at", table_name="tool_clicks")
    op.drop_table("tool_clicks")
    op.drop_index("ix_tools_listing", table_name="tools")
    op.drop_index("uq_tools_name_lower", table_name="tools")
    op.drop_table("tools")
