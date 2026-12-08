"""group budget and timeframe

Revision ID: 9d2c6a1b7f4e
Revises: 40423cc524f7
Create Date: 2026-12-08 18:05:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9d2c6a1b7f4e"
down_revision: str | Sequence[str] | None = "40423cc524f7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add nullable group budget and timeframe fields."""
    op.add_column("groups", sa.Column("budget_minor", sa.BigInteger(), nullable=True))
    op.add_column("groups", sa.Column("start_date", sa.Date(), nullable=True))
    op.add_column("groups", sa.Column("end_date", sa.Date(), nullable=True))
    op.create_check_constraint(
        "budget_positive",
        "groups",
        "budget_minor is null or budget_minor > 0",
    )
    op.create_check_constraint(
        "dates_ordered",
        "groups",
        "start_date is null or end_date is null or start_date <= end_date",
    )


def downgrade() -> None:
    """Remove group budget and timeframe fields."""
    op.drop_constraint("dates_ordered", "groups", type_="check")
    op.drop_constraint("budget_positive", "groups", type_="check")
    op.drop_column("groups", "end_date")
    op.drop_column("groups", "start_date")
    op.drop_column("groups", "budget_minor")
