"""Schedule handlers."""

from aiogram import F, Router
from aiogram.types import CallbackQuery

from teleflow.app.bot.keyboards.pagination import back_keyboard
from teleflow.app.config import get_settings
from teleflow.app.core.i18n import translate

router = Router()


@router.callback_query(F.data == "schedule:overview")
async def schedule_overview(callback: CallbackQuery) -> None:
    locale = get_settings().default_language
    await callback.message.edit_text(
        translate("menu.schedule_loop", locale=locale),
        reply_markup=back_keyboard(locale),
    )
    await callback.answer()

