"""targeted group invitations

Revision ID: f4d9c2a7b1e8
Revises: e2b7f3c4d5a6
Create Date: 2026-12-12 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f4d9c2a7b1e8"
down_revision: str | Sequence[str] | None = "e2b7f3c4d5a6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create targeted invitations for existing users."""
    op.create_table(
        "group_invitations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("invited_user_id", sa.Uuid(), nullable=False),
        sa.Column("invited_by", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="pending", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status in ('pending', 'accepted', 'declined', 'revoked')",
            name="ck_group_invitations_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["group_id"],
            ["groups.id"],
            name="fk_group_invitations_group_id_groups",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["invited_user_id"],
            ["users.id"],
            name="fk_group_invitations_invited_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["invited_by"],
            ["users.id"],
            name="fk_group_invitations_invited_by_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_group_invitations"),
    )
    op.create_index(
        "uq_group_invitations_pending",
        "group_invitations",
        ["group_id", "invited_user_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
        sqlite_where=sa.text("status = 'pending'"),
    )
    op.create_index(
        "ix_group_invitations_invited_user_status",
        "group_invitations",
        ["invited_user_id", "status"],
    )
    op.create_index(
        "ix_group_invitations_group_status",
        "group_invitations",
        ["group_id", "status"],
    )


def downgrade() -> None:
    """Remove targeted group invitations."""
    op.drop_index(
        "ix_group_invitations_group_status",
        table_name="group_invitations",
    )
    op.drop_index(
        "ix_group_invitations_invited_user_status",
        table_name="group_invitations",
    )
    op.drop_index(
        "uq_group_invitations_pending",
        table_name="group_invitations",
    )
    op.drop_table("group_invitations")
