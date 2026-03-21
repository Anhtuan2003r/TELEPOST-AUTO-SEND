"""Group browser keyboard."""

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from teleflow.app.core.i18n import translate


def groups_browser_keyboard(locale: str = "vi") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=translate("groups.refresh", locale), callback_data="groups:refresh")
    builder.button(text=translate("menu.back", locale), callback_data="menu:main")
    builder.adjust(1)
    return builder.as_markup()
