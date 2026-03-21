"""Telegram bot runtime wrapper."""

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from teleflow.app.bot.handlers import register_handlers
from teleflow.app.config import get_settings

logger = logging.getLogger(__name__)


class BotRunner:
    """Owns bot lifecycle."""

    def __init__(self) -> None:
        settings = get_settings()
        self._bot = Bot(token=settings.bot_token) if settings.bot_token else None
        self._dispatcher = Dispatcher(storage=MemoryStorage())
        self._polling_task: asyncio.Task | None = None
        register_handlers(self._dispatcher)

    async def start(self) -> None:
        """Start background bot polling."""

        if self._bot is None:
            logger.warning("BOT_TOKEN is not configured; bot polling is disabled.")
            return
        if self._polling_task and not self._polling_task.done():
            return

        await self._bot.delete_webhook(drop_pending_updates=False)
        self._polling_task = asyncio.create_task(
            self._dispatcher.start_polling(self._bot, handle_signals=False)
        )

    async def stop(self) -> None:
        """Stop polling and close bot resources."""

        if self._polling_task is not None:
            self._polling_task.cancel()
            try:
                await self._polling_task
            except asyncio.CancelledError:
                pass
            self._polling_task = None
        if self._bot is not None:
            await self._bot.session.close()
