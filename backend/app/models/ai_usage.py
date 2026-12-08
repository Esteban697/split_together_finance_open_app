from datetime import date
from uuid import UUID

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AIUsageDaily(Base):
    """Per-user, per-feature daily counter for paid model calls."""

    __tablename__ = "ai_usage_daily"
    __table_args__ = (
        CheckConstraint("call_count >= 0", name="call_count_non_negative"),
        Index("ix_ai_usage_daily_usage_date", "usage_date"),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    feature: Mapped[str] = mapped_column(String(32), primary_key=True)
    usage_date: Mapped[date] = mapped_column(Date, primary_key=True)
    call_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
    )
