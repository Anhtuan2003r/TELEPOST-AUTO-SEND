"""Group/topic browser handlers."""

from aiogram import F, Router
from aiogram.types import CallbackQuery

from teleflow.app.config import get_settings
from teleflow.app.bot.keyboards.groups import groups_browser_keyboard
from teleflow.app.core.i18n import translate

router = Router()


@router.callback_query(F.data == "groups:browse")
async def browse_groups(callback: CallbackQuery) -> None:
    locale = get_settings().default_language
    await callback.message.edit_text(
        f"{translate('groups.title', locale=locale)}\n\n{translate('groups.guide', locale=locale)}",
        reply_markup=groups_browser_keyboard(locale),
    )
    await callback.answer()
