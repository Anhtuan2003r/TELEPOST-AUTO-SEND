"""Factory for Telegram adapters."""

from teleflow.app.db.models.telegram_account import SessionType
from teleflow.app.telegram_clients.base import TelegramUserClientAdapter
from teleflow.app.telegram_clients.pyrogram_client import PyrogramUserClientAdapter
from teleflow.app.telegram_clients.telethon_client import TelethonUserClientAdapter


class TelegramClientFactory:
    """Instantiate adapter implementations from session type."""

    @staticmethod
    def create(session_string: str, session_type: SessionType = SessionType.TELETHON) -> TelegramUserClientAdapter:
        if session_type == SessionType.PYROGRAM:
            return PyrogramUserClientAdapter(session_string)
        return TelethonUserClientAdapter(session_string)

