"""Admin-oriented service helpers."""

from sqlalchemy.ext.asyncio import AsyncSession

from teleflow.app.db.repositories.user import UserRepository


class AdminService:
    """Admin panel operations."""

    def __init__(self, session: AsyncSession) -> None:
        self.users = UserRepository(session)

    async def list_broadcast_targets(self) -> list[int]:
        users = await self.users.list_all()
        return [user.telegram_bot_user_id for user in users]

    async def get_basic_stats(self) -> dict[str, int]:
        users = await self.users.list_all()
        return {
            "total_users": len(users),
            "admin_users": len([user for user in users if user.is_admin]),
        }
