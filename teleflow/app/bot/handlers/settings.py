"""Settings handlers."""

from aiogram import F, Router
from aiogram.types import CallbackQuery

from teleflow.app.config import get_settings
from teleflow.app.core.i18n import translate
from teleflow.app.bot.keyboards.settings import settings_keyboard

router = Router()


@router.callback_query(F.data == "settings:open")
async def open_settings(callback: CallbackQuery) -> None:
    locale = get_settings().default_language
    await callback.message.edit_text(
        f"{translate('settings.title', locale=locale)}\n\n{translate('settings.guide', locale=locale)}",
        reply_markup=settings_keyboard(locale),
    )
    await callback.answer()

