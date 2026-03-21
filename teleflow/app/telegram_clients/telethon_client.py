"""Telethon-based Telegram adapter."""

from telethon import TelegramClient
from telethon.errors import ChannelForumMissingError, FloodWaitError
from telethon.sessions import StringSession
from telethon.tl.functions.messages import GetForumTopicsRequest

from teleflow.app.config import get_settings
from teleflow.app.core.exceptions import TelegramClientError
from teleflow.app.telegram_clients.base import TelegramUserClientAdapter


class TelethonUserClientAdapter(TelegramUserClientAdapter):
    """Primary Telegram userbot adapter built on Telethon."""

    def __init__(self, session_string: str) -> None:
        settings = get_settings()
        self._client = TelegramClient(
            StringSession(session_string),
            settings.telegram_api_id,
            settings.telegram_api_hash,
        )

    async def connect(self) -> None:
        await self._client.connect()

    async def disconnect(self) -> None:
        await self._client.disconnect()

    async def validate_session(self) -> bool:
        await self.connect()
        return await self._client.is_user_authorized()

    async def get_me(self) -> dict:
        me = await self._client.get_me()
        if me is None:
            raise TelegramClientError("Unable to fetch account info.")
        return {
            "telegram_user_id": me.id,
            "display_name": " ".join(part for part in [me.first_name, me.last_name] if part),
            "username": me.username,
            "phone": me.phone,
        }

    async def list_dialogs(self, limit: int = 1000) -> list[dict]:
        dialogs = await self._client.get_dialogs(limit=limit)
        return [
            {
                "id": dialog.id,
                "title": dialog.name,
                "type": dialog.entity.__class__.__name__.lower(),
                "is_forum": bool(getattr(dialog.entity, "forum", False)),
            }
            for dialog in dialogs
        ]

    async def list_topics(self, chat_id: int) -> list[dict]:
        try:
            peer = await self._client.get_input_entity(chat_id)
            result = await self._client(
                GetForumTopicsRequest(
                    peer=peer,
                    offset_date=None,
                    offset_id=0,
                    offset_topic=0,
                    limit=100,
                    q=None,
                )
            )
        except ChannelForumMissingError:
            return []

        topics: list[dict] = []
        for topic in result.topics:
            is_closed = bool(getattr(topic, "closed", False))
            is_hidden = bool(getattr(topic, "hidden", False))
            topics.append(
                {
                    "id": topic.id,
                    "title": topic.title,
                    "is_closed": is_closed,
                    "is_hidden": is_hidden,
                    "is_selectable": not is_closed and not is_hidden,
                }
            )
        return topics

    async def send_text(self, chat_id: int, text: str, topic_id: int | None = None) -> dict:
        try:
            message = await self._client.send_message(chat_id, text, reply_to=topic_id)
            return {"message_id": message.id}
        except FloodWaitError as exc:
            raise TelegramClientError(f"Flood wait: {exc.seconds}") from exc

    async def send_photo(
        self,
        chat_id: int,
        file_path: str,
        caption: str = "",
        topic_id: int | None = None,
    ) -> dict:
        try:
            message = await self._client.send_file(chat_id, file=file_path, caption=caption, reply_to=topic_id)
            return {"message_id": message.id}
        except FloodWaitError as exc:
            raise TelegramClientError(f"Flood wait: {exc.seconds}") from exc

    async def send_video(
        self,
        chat_id: int,
        file_path: str,
        caption: str = "",
        topic_id: int | None = None,
    ) -> dict:
        return await self.send_photo(chat_id=chat_id, file_path=file_path, caption=caption, topic_id=topic_id)

