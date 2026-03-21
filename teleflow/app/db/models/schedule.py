"""Campaign schedule model."""

import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from teleflow.app.db.base import Base, TimestampMixin


class IntervalType(str, enum.Enum):
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    CUSTOM = "custom"


class Schedule(TimestampMixin, Base):
    """Scheduling configuration for a campaign."""

    __tablename__ = "schedules"

    id: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id"), unique=True)
    mode: Mapped[str] = mapped_column(String(32))
    run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    interval_type: Mapped[IntervalType | None] = mapped_column(default=None)
    interval_value: Mapped[int | None] = mapped_column(Integer)
    weekdays_json: Mapped[str | None] = mapped_column(Text)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Ho_Chi_Minh")
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    campaign = relationship("Campaign", back_populates="schedule")

