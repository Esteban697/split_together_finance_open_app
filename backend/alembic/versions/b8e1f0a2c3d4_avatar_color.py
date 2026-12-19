"""avatar color

Revision ID: b8e1f0a2c3d4
Revises: f4d9c2a7b1e8
Create Date: 2026-12-19 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b8e1f0a2c3d4"
down_revision: str | Sequence[str] | None = "f4d9c2a7b1e8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add a per-user animated letter avatar color."""
    op.add_column("users", sa.Column("avatar_color", sa.String(length=20), nullable=True))
    op.create_check_constraint(
        "avatar_color_allowed",
        "users",
        "avatar_color is null or avatar_color in "
        "('mint','sky','violet','amber','rose','lime','cyan','fuchsia','orange','emerald')",
    )


def downgrade() -> None:
    """Remove the avatar color preference."""
    op.drop_constraint("avatar_color_allowed", "users", type_="check")
    op.drop_column("users", "avatar_color")
