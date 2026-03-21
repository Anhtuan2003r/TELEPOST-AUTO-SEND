"""Referral placeholder model."""

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from teleflow.app.db.base import Base


class Referral(Base):
    """Referral relationship placeholder."""

    __tablename__ = "referrals"

    id: Mapped[int] = mapped_column(primary_key=True)
    referrer_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    referred_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    referral_code: Mapped[str] = mapped_column(String(64), unique=True)
    reward_status: Mapped[str] = mapped_column(String(64), default="pending")
    metadata_json: Mapped[str | None] = mapped_column(Text)

