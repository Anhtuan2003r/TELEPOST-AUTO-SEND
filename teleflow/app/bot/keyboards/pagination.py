"""Pagination and navigation keyboards."""

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from teleflow.app.core.i18n import translate


def back_keyboard(locale: str = "vi") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=translate("menu.back", locale), callback_data="menu:main")
    return builder.as_markup()

