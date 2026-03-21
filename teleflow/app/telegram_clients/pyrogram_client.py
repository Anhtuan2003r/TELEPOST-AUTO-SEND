"""Optional Pyrogram adapter scaffold."""

from teleflow.app.core.exceptions import TelegramClientError
from teleflow.app.telegram_clients.base import TelegramUserClientAdapter


class PyrogramUserClientAdapter(TelegramUserClientAdapter):
    """Secondary adapter scaffold for future compatibility."""

    def __init__(self, session_string: str) -> None:
        self._session_string = session_string

    async def connect(self) -> None:
        raise TelegramClientError("Pyrogram adapter scaffold is not implemented yet.")

    async def disconnect(self) -> None:
        return None

    async def validate_session(self) -> bool:
        raise TelegramClientError("Pyrogram adapter scaffold is not implemented yet.")

    async def get_me(self) -> dict:
        raise TelegramClientError("Pyrogram adapter scaffold is not implemented yet.")

    async def list_dialogs(self, limit: int = 1000) -> list[dict]:
        raise TelegramClientError("Pyrogram adapter scaffold is not implemented yet.")

    async def list_topics(self, chat_id: int) -> list[dict]:
        raise TelegramClientError("Pyrogram adapter scaffold is not implemented yet.")

    async def send_text(self, chat_id: int, text: str, topic_id: int | None = None) -> dict:
        raise TelegramClientError("Pyrogram adapter scaffold is not implemented yet.")

    async def send_photo(
        self,
        chat_id: int,
        file_path: str,
        caption: str = "",
        topic_id: int | None = None,
    ) -> dict:
        raise TelegramClientError("Pyrogram adapter scaffold is not implemented yet.")

    async def send_video(
        self,
        chat_id: int,
        file_path: str,
        caption: str = "",
        topic_id: int | None = None,
    ) -> dict:
        raise TelegramClientError("Pyrogram adapter scaffold is not implemented yet.")

