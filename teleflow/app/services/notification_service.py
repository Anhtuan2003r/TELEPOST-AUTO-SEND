"""Notification helper service."""

import logging

from aiogram import Bot

logger = logging.getLogger(__name__)


class NotificationService:
    """Placeholder notification transport."""

    async def notify(self, user_id: int, message: str) -> None:
        logger.info("Notify user=%s message=%s", user_id, message)

    async def broadcast(self, bot: Bot, user_ids: list[int], message: str) -> int:
        """Send a notification to each known user."""

        sent_count = 0
        for user_id in user_ids:
            try:
                await bot.send_message(chat_id=user_id, text=message)
                sent_count += 1
            except Exception as exc:  # pragma: no cover - network and Telegram failures depend on runtime
                logger.warning("Broadcast failed for user=%s error=%s", user_id, exc)
        return sent_count
