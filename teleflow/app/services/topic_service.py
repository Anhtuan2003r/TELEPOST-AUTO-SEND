"""Topic service wrapper."""

from teleflow.app.db.models.telegram_account import TelegramAccount
from teleflow.app.services.target_service import TargetService


class TopicService:
    """Thin wrapper for topic-specific reads."""

    def __init__(self) -> None:
        self.targets = TargetService()

    async def list_topics(self, account: TelegramAccount, decrypted_session: str, chat_id: int) -> list[dict]:
        return await self.targets.list_topics(account, decrypted_session, chat_id)

