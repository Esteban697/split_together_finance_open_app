from datetime import date
from uuid import UUID

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class WriteUsageDaily(Base):
    """Per-user daily counter for storage-growing writes."""

    __tablename__ = "write_usage_daily"
    __table_args__ = (
        CheckConstraint("write_count >= 0", name="write_count_non_negative"),
        Index("ix_write_usage_daily_usage_date", "usage_date"),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    usage_date: Mapped[date] = mapped_column(Date, primary_key=True)
    write_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
    )
