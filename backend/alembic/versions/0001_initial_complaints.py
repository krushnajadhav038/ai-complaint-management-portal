"""Initial complaints table schema

Revision ID: 0001_initial_complaints
Revises:
Create Date: 2026-12-30 21:35:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_complaints"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

complaint_category = sa.Enum(
    "Late Delivery",
    "Product Bug",
    "Manufacturing Issue",
    "Invoice Issue",
    "Assembling Issue",
    name="complaint_category",
)

complaint_priority = sa.Enum(
    "Low",
    "Medium",
    "High",
    name="complaint_priority",
)

complaint_status = sa.Enum(
    "Pending",
    "In Progress",
    "Resolved",
    name="complaint_status",
)


def upgrade() -> None:
    op.create_table(
        "complaints",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("customer_name", sa.String(length=120), nullable=True),
        sa.Column("customer_email", sa.String(length=255), nullable=True),
        sa.Column("order_reference", sa.String(length=80), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=100), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("transcript", sa.Text(), nullable=False),
        sa.Column("detected_language", sa.String(length=32), nullable=True),
        sa.Column("stt_provider", sa.String(length=64), nullable=False),
        sa.Column("product", sa.String(length=160), nullable=False),
        sa.Column("category", complaint_category, nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("priority", complaint_priority, nullable=False),
        sa.Column("priority_reason", sa.Text(), nullable=True),
        sa.Column("llm_provider", sa.String(length=64), nullable=False),
        sa.Column(
            "status",
            complaint_status,
            server_default="Pending",
            nullable=False,
        ),
        sa.Column("admin_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("stored_filename"),
    )
    op.create_index("ix_complaints_product", "complaints", ["product"])
    op.create_index("ix_complaints_category", "complaints", ["category"])
    op.create_index("ix_complaints_priority", "complaints", ["priority"])
    op.create_index("ix_complaints_status", "complaints", ["status"])
    op.create_index("ix_complaints_created_at", "complaints", ["created_at"])
    op.create_index(
        "ix_complaints_product_category", "complaints", ["product", "category"]
    )
    op.create_index(
        "ix_complaints_priority_created", "complaints", ["priority", "created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_complaints_priority_created", table_name="complaints")
    op.drop_index("ix_complaints_product_category", table_name="complaints")
    op.drop_index("ix_complaints_created_at", table_name="complaints")
    op.drop_index("ix_complaints_status", table_name="complaints")
    op.drop_index("ix_complaints_priority", table_name="complaints")
    op.drop_index("ix_complaints_category", table_name="complaints")
    op.drop_index("ix_complaints_product", table_name="complaints")
    op.drop_table("complaints")
    complaint_status.drop(op.get_bind(), checkfirst=True)
    complaint_priority.drop(op.get_bind(), checkfirst=True)
    complaint_category.drop(op.get_bind(), checkfirst=True)
