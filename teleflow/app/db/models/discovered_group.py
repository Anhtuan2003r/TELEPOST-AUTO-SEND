"""Model for tracking discovered and joined groups throughout their marketing lifecycle."""

from datetime import datetime
from sqlalchemy import String, Integer, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from teleflow.app.db.base import Base, TimestampMixin
from teleflow.app.db.models.telegram_account import TelegramAccount


class DiscoveredGroup(TimestampMixin, Base):
    """History of groups discovered and joined by TargetDiscoveryService."""
    
    __tablename__ = "discovered_groups_v2"  # Using v2 to force a fresh schema locally without Alembic conflicts

    id: Mapped[int] = mapped_column(primary_key=True)
    link: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    title: Mapped[str | None] = mapped_column(String(255))
    keyword: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(50), default="active")  # active, completed, failed, restricted, joined_previously
    
    # Active Lifecycle fields
    spam_count: Mapped[int] = mapped_column(Integer, default=0)
    max_spams: Mapped[int] = mapped_column(Integer, default=20)
    last_spammed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    joined_by_account_id: Mapped[int | None] = mapped_column(ForeignKey("telegram_accounts.id"), nullable=True)
    
    account = relationship("TelegramAccount", foreign_keys=[joined_by_account_id])
