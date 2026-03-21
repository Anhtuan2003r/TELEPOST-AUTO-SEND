"""Telegram adapter abstraction."""

from abc import ABC, abstractmethod


class TelegramUserClientAdapter(ABC):
    """Interface used by business services."""

    @abstractmethod
    async def connect(self) -> None:
        """Connect the client."""

    @abstractmethod
    async def disconnect(self) -> None:
        """Disconnect the client."""

    @abstractmethod
    async def validate_session(self) -> bool:
        """Validate session string."""

    @abstractmethod
    async def get_me(self) -> dict:
        """Return current account profile."""

    @abstractmethod
    async def list_dialogs(self, limit: int = 1000) -> list[dict]:
        """List available dialogs."""

    @abstractmethod
    async def list_topics(self, chat_id: int) -> list[dict]:
        """List topics for a forum-enabled chat."""

    @abstractmethod
    async def send_text(self, chat_id: int, text: str, topic_id: int | None = None) -> dict:
        """Send a text message."""

    @abstractmethod
    async def send_photo(
        self,
        chat_id: int,
        file_path: str,
        caption: str = "",
        topic_id: int | None = None,
    ) -> dict:
        """Send a photo."""

    @abstractmethod
    async def send_video(
        self,
        chat_id: int,
        file_path: str,
        caption: str = "",
        topic_id: int | None = None,
    ) -> dict:
        """Send a video."""
