"""Admin keyboard builders."""

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from teleflow.app.core.i18n import translate


def admin_panel_keyboard(locale: str = "vi") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=translate("admin.broadcast", locale), callback_data="admin:broadcast")
    builder.button(text=translate("admin.stats", locale), callback_data="admin:stats")
    builder.button(text=translate("menu.back", locale), callback_data="menu:main")
    builder.adjust(1)
    return builder.as_markup()
