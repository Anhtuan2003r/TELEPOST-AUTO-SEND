"""Authentication and user bootstrap service."""

from sqlalchemy.ext.asyncio import AsyncSession

from teleflow.app.config import get_settings
from teleflow.app.db.models.user import User
from teleflow.app.db.repositories.plan import PlanRepository
from teleflow.app.db.repositories.user import UserRepository


class AuthService:
    """Ensure a product user exists for bot interactions."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.plans = PlanRepository(session)

    async def get_or_create_user(
        self,
        telegram_bot_user_id: int,
        username: str | None,
        full_name: str,
        language_code: str | None,
    ) -> User:
        """Load or create the TeleFlow user record."""

        user = await self.users.get_by_bot_user_id(telegram_bot_user_id)
        if user:
            return user

        await self.plans.seed_defaults()
        free_plan = await self.plans.get_by_code("free")
        user = User(
            telegram_bot_user_id=telegram_bot_user_id,
            username=username,
            full_name=full_name,
            language_code=language_code or "vi",
            active_plan_id=free_plan.id if free_plan else None,
            is_admin=telegram_bot_user_id in get_settings().admin_ids,
        )
        await self.users.save(user)
        await self.session.commit()
        return user

