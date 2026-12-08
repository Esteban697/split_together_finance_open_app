"""rate limit minutes

Revision ID: e2b7f3c4d5a6
Revises: d1a6e7b2c9f4
Create Date: 2026-12-08 21:40:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e2b7f3c4d5a6"
down_revision: str | Sequence[str] | None = "d1a6e7b2c9f4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the shared per-minute burst limiter."""
    op.create_table(
        "rate_limit_minutes",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("feature", sa.String(length=32), nullable=False),
        sa.Column("window_minute", sa.Integer(), nullable=False),
        sa.Column("call_count", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint(
            "call_count >= 0",
            name="ck_rate_limit_minutes_call_count_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_rate_limit_minutes_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "user_id",
            "feature",
            "window_minute",
            name="pk_rate_limit_minutes",
        ),
    )
    op.create_index(
        "ix_rate_limit_minutes_window_minute",
        "rate_limit_minutes",
        ["window_minute"],
    )


def downgrade() -> None:
    """Remove the shared per-minute burst limiter."""
    op.drop_index(
        "ix_rate_limit_minutes_window_minute",
        table_name="rate_limit_minutes",
    )
    op.drop_table("rate_limit_minutes")
