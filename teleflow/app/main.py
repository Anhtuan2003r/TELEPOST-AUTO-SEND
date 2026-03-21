"""Application bootstrap for TeleFlow."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from teleflow.app.api.routes.health import router as health_router
from teleflow.app.bot.runner import BotRunner
from teleflow.app.config import get_settings
from teleflow.app.core.logging import configure_logging
from teleflow.app.db.session import init_db
from teleflow.app.scheduler.runner import get_scheduler_runner


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize application resources."""

    settings = get_settings()
    configure_logging(settings.log_level)
    await init_db()

    scheduler = get_scheduler_runner()
    await scheduler.start()
    await scheduler.sync_enabled_campaigns()

    bot_runner = BotRunner()
    await bot_runner.start()
    try:
        yield
    finally:
        await bot_runner.stop()
        await scheduler.stop()


app = FastAPI(title="TeleFlow", version="1.0.0", lifespan=lifespan)
app.include_router(health_router, prefix="/api")

