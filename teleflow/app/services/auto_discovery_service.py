"""Background service strictly for executing parallel search cycles over active clones."""

import logging
import random

from aiogram import Bot
from sqlalchemy import select

from teleflow.app.config import get_settings
from teleflow.app.db.models.telegram_account import TelegramAccount
from teleflow.app.db.session import AsyncSessionFactory
from teleflow.app.services.target_discovery_service import TargetDiscoveryService

logger = logging.getLogger(__name__)


async def run_auto_discovery_cycle() -> None:
    """Scheduled job to pull links and distribute them to active clones."""

    settings = get_settings()
    if not settings.discovery_is_running:
        return

    keywords_raw = settings.search_keywords
    if not keywords_raw:
        return

    keywords = [keyword.strip() for keyword in keywords_raw.split(",") if keyword.strip()]
    if not keywords:
        return

    target_keyword = random.choice(keywords)
    logger.info("Bat dau chu ky Auto-Discovery cho chuoi: '%s' (DexScreener API)", target_keyword)

    bot = Bot(token=settings.bot_token) if settings.bot_token else None
    try:
        async with AsyncSessionFactory() as session:
            result = await session.execute(select(TelegramAccount).where(TelegramAccount.is_active == True))
            accounts = result.scalars().all()
            if not accounts:
                logger.warning("Khong co tai khoan clone nao active de cao link.")
                return

            service = TargetDiscoveryService(session, bot)
            await service.process_parallel_discovery(target_keyword, list(accounts))
    finally:
        if bot is not None:
            await bot.session.close()

    logger.info("Hoan tat chu ky discovery. Chu ky tiep theo sau 5 phut.")
