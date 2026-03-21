"""Dialog and topic browsing service."""

from teleflow.app.db.models.telegram_account import TelegramAccount
from teleflow.app.telegram_clients.factory import TelegramClientFactory


class TargetService:
    """Read dialogs and topics from a connected Telegram account."""

    async def list_dialogs(self, account: TelegramAccount, decrypted_session: str, limit: int = 1000) -> list[dict]:
        client = TelegramClientFactory.create(decrypted_session, account.session_type)
        try:
            await client.connect()
            return await client.list_dialogs(limit=limit)
        finally:
            await client.disconnect()

    async def list_topics(self, account: TelegramAccount, decrypted_session: str, chat_id: int) -> list[dict]:
        client = TelegramClientFactory.create(decrypted_session, account.session_type)
        try:
            await client.connect()
            return await client.list_topics(chat_id=chat_id)
        finally:
            await client.disconnect()

