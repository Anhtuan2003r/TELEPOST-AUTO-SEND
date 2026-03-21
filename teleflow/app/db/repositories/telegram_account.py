"""Telegram account repository."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from teleflow.app.db.models.telegram_account import TelegramAccount


class TelegramAccountRepository:
    """Persistence helpers for telegram accounts."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_by_user(self, user_id: int) -> list[TelegramAccount]:
        result = await self.session.execute(
            select(TelegramAccount)
            .where(TelegramAccount.user_id == user_id)
            .order_by(TelegramAccount.created_at.desc())
        )
        return list(result.scalars().all())

    async def get(self, account_id: int) -> TelegramAccount | None:
        result = await self.session.execute(
            select(TelegramAccount).where(TelegramAccount.id == account_id)
        )
        return result.scalar_one_or_none()

    async def save(self, account: TelegramAccount) -> TelegramAccount:
        self.session.add(account)
        await self.session.flush()
        return account

