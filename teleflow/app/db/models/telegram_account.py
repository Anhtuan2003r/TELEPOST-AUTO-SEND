"""Telegram account model."""

import enum

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from teleflow.app.db.base import Base, TimestampMixin


class SessionType(str, enum.Enum):
    TELETHON = "telethon"
    PYROGRAM = "pyrogram"


class TelegramAccount(TimestampMixin, Base):
    """Connected Telegram user account."""

    __tablename__ = "telegram_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    account_label: Mapped[str] = mapped_column(String(255))
    telegram_user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    username: Mapped[str | None] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(32))
    encrypted_session_string: Mapped[str] = mapped_column(Text)
    session_type: Mapped[SessionType] = mapped_column(default=SessionType.TELETHON)
    proxy_config_json: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    last_validated_at: Mapped[str | None] = mapped_column(DateTime(timezone=True))

    user = relationship("User", back_populates="accounts")
    campaigns = relationship("Campaign", back_populates="telegram_account")

