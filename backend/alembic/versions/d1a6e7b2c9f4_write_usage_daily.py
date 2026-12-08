"""write usage daily quota

Revision ID: d1a6e7b2c9f4
Revises: b7e4c1a9d2f6
Create Date: 2026-12-08 21:10:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d1a6e7b2c9f4"
down_revision: str | Sequence[str] | None = "b7e4c1a9d2f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the per-user daily write counter."""
    op.create_table(
        "write_usage_daily",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("usage_date", sa.Date(), nullable=False),
        sa.Column("write_count", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint(
            "write_count >= 0",
            name="ck_write_usage_daily_write_count_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_write_usage_daily_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "usage_date", name="pk_write_usage_daily"),
    )
    op.create_index(
        "ix_write_usage_daily_usage_date",
        "write_usage_daily",
        ["usage_date"],
    )


def downgrade() -> None:
    """Remove the per-user daily write counter."""
    op.drop_index("ix_write_usage_daily_usage_date", table_name="write_usage_daily")
    op.drop_table("write_usage_daily")
