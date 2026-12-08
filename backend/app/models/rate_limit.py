from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RateLimitMinute(Base):
    """Per-user, per-feature fixed-window counter keyed by Unix minute."""

    __tablename__ = "rate_limit_minutes"
    __table_args__ = (
        CheckConstraint("call_count >= 0", name="call_count_non_negative"),
        Index("ix_rate_limit_minutes_window_minute", "window_minute"),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    feature: Mapped[str] = mapped_column(String(32), primary_key=True)
    window_minute: Mapped[int] = mapped_column(Integer, primary_key=True)
    call_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
    )
