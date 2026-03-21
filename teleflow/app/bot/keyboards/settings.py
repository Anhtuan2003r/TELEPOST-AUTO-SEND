"""Settings keyboard."""

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from teleflow.app.core.i18n import translate


def settings_keyboard(locale: str = "vi") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=translate("settings.language", locale), callback_data="settings:language")
    builder.button(text=translate("settings.account", locale), callback_data="settings:account")
    builder.button(text=translate("settings.timezone", locale), callback_data="settings:timezone")
    builder.button(text=translate("menu.back", locale), callback_data="menu:main")
    builder.adjust(1)
    return builder.as_markup()
