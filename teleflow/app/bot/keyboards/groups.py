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

def discovery_dashboard_keyboard(is_running: bool, locale: str = "vi") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="📝 Đổi Từ Khóa", callback_data="groups:set_keywords")
    if is_running:
        builder.button(text="🔴 Tắt Máy Cào (Đang Chạy...)", callback_data="groups:toggle_discovery")
    else:
        builder.button(text="🟢 Bật Máy Cào (Đang Dừng)", callback_data="groups:toggle_discovery")
    builder.button(text=translate("menu.back", locale), callback_data="menu:main")
    builder.adjust(1)
    return builder.as_markup()
