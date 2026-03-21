"""User repository."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from teleflow.app.db.models.user import User


class UserRepository:
    """Persistence helpers for users."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_bot_user_id(self, telegram_bot_user_id: int) -> User | None:
        result = await self.session.execute(
            select(User)
            .where(User.telegram_bot_user_id == telegram_bot_user_id)
            .options(selectinload(User.active_plan))
        )
        return result.scalar_one_or_none()

    async def get(self, user_id: int) -> User | None:
        result = await self.session.execute(
            select(User).where(User.id == user_id).options(selectinload(User.active_plan))
        )
        return result.scalar_one_or_none()

    async def list_all(self) -> list[User]:
        result = await self.session.execute(select(User).order_by(User.created_at.asc()))
        return list(result.scalars().all())

    async def save(self, user: User) -> User:
        self.session.add(user)
        await self.session.flush()
        return user

