"""ai usage daily quota

Revision ID: b7e4c1a9d2f6
Revises: 9d2c6a1b7f4e
Create Date: 2026-12-08 20:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7e4c1a9d2f6"
down_revision: str | Sequence[str] | None = "9d2c6a1b7f4e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the per-user AI call quota counter."""
    op.create_table(
        "ai_usage_daily",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("feature", sa.String(length=32), nullable=False),
        sa.Column("usage_date", sa.Date(), nullable=False),
        sa.Column("call_count", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint(
            "call_count >= 0",
            name="ck_ai_usage_daily_call_count_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_ai_usage_daily_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "user_id",
            "feature",
            "usage_date",
            name="pk_ai_usage_daily",
        ),
    )
    op.create_index(
        "ix_ai_usage_daily_usage_date",
        "ai_usage_daily",
        ["usage_date"],
    )


def downgrade() -> None:
    """Remove the per-user AI call quota counter."""
    op.drop_index("ix_ai_usage_daily_usage_date", table_name="ai_usage_daily")
    op.drop_table("ai_usage_daily")
