"""Campaign model."""

import enum

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from teleflow.app.db.base import Base, TimestampMixin


class CampaignContentType(str, enum.Enum):
    TEXT = "text"
    PHOTO = "photo"
    VIDEO = "video"
    MIXED = "mixed"


class ScheduleMode(str, enum.Enum):
    ONCE = "once"
    RECURRING = "recurring"
    LOOP = "loop"


class CampaignStatus(str, enum.Enum):
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    ARCHIVED = "archived"


class Campaign(TimestampMixin, Base):
    """Reusable outbound campaign."""

    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    telegram_account_id: Mapped[int] = mapped_column(ForeignKey("telegram_accounts.id"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    content_type: Mapped[CampaignContentType] = mapped_column(default=CampaignContentType.TEXT)
    message_text: Mapped[str | None] = mapped_column(Text)
    media_path: Mapped[str | None] = mapped_column(String(1024))
    media_file_id: Mapped[str | None] = mapped_column(String(255))
    extra_payload_json: Mapped[str | None] = mapped_column(Text)
    schedule_mode: Mapped[ScheduleMode] = mapped_column(default=ScheduleMode.ONCE)
    status: Mapped[CampaignStatus] = mapped_column(default=CampaignStatus.DRAFT)
    is_loop_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    min_delay_seconds: Mapped[int] = mapped_column(Integer, default=1)
    max_delay_seconds: Mapped[int] = mapped_column(Integer, default=3)
    retry_limit: Mapped[int] = mapped_column(Integer, default=1)
    stop_on_fatal_error: Mapped[bool] = mapped_column(Boolean, default=False)

    user = relationship("User", back_populates="campaigns")
    telegram_account = relationship("TelegramAccount", back_populates="campaigns")
    targets = relationship("CampaignTarget", back_populates="campaign", cascade="all, delete-orphan")
    schedule = relationship("Schedule", back_populates="campaign", uselist=False, cascade="all, delete-orphan")
    runs = relationship("CampaignRun", back_populates="campaign", cascade="all, delete-orphan")

