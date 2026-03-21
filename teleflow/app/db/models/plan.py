"""Subscription plan model."""

from decimal import Decimal

from sqlalchemy import Boolean, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from teleflow.app.db.base import Base, TimestampMixin


class Plan(TimestampMixin, Base):
    """Subscription plan feature flags."""

    __tablename__ = "plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(128))
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    max_accounts: Mapped[int] = mapped_column(default=1)
    max_groups: Mapped[int] = mapped_column(default=3)
    allow_loop: Mapped[bool] = mapped_column(Boolean, default=False)
    allow_rich_media: Mapped[bool] = mapped_column(Boolean, default=False)
    allow_multi_account: Mapped[bool] = mapped_column(Boolean, default=False)
    allow_reports: Mapped[bool] = mapped_column(Boolean, default=False)
    allow_proxy: Mapped[bool] = mapped_column(Boolean, default=False)

    users = relationship("User", back_populates="active_plan")

