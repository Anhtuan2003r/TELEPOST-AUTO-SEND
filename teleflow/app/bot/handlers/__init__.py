"""Register bot handlers."""

from aiogram import Dispatcher

from teleflow.app.bot.handlers.admin import router as admin_router
# from teleflow.app.bot.handlers.auth import router as auth_router
from teleflow.app.bot.handlers.billing import router as billing_router
from teleflow.app.bot.handlers.campaign import router as campaign_router
from teleflow.app.bot.handlers.groups import router as groups_router
from teleflow.app.bot.handlers.menu import router as menu_router
from teleflow.app.bot.handlers.schedule import router as schedule_router
from teleflow.app.bot.handlers.settings import router as settings_router
from teleflow.app.bot.handlers.start import router as start_router


def register_handlers(dispatcher: Dispatcher) -> None:
    dispatcher.include_router(start_router)
    dispatcher.include_router(admin_router)
    # dispatcher.include_router(auth_router)
    dispatcher.include_router(menu_router)
    dispatcher.include_router(campaign_router)
    dispatcher.include_router(groups_router)
    dispatcher.include_router(schedule_router)
    dispatcher.include_router(billing_router)
    dispatcher.include_router(settings_router)

