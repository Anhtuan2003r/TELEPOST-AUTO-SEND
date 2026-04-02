"""Main menu keyboard builders."""

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from teleflow.app.core.i18n import translate


def main_menu_keyboard(locale: str = "vi") -> InlineKeyboardMarkup:
    return build_main_menu_keyboard(locale=locale, include_admin=False)


def build_main_menu_keyboard(locale: str = "vi", include_admin: bool = False) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🔍 1. Bảng Điều Khiển Auto-Quét Nhóm", callback_data="groups:dashboard")
    builder.button(text="💌 2. Thiết Lập Lời Chào Spam", callback_data="groups:set_spam")
    builder.button(text="📊 3. Thống Kê Auto-Marketing", callback_data="groups:stats")
    builder.button(text="📋 4. Xem Danh Sách Nhóm Đã Join", callback_data="groups:list_active")
    builder.button(text="⚡ 5. Test Bắn Spam Ngay (Bỏ qua 5h)", callback_data="groups:test_spam")
    builder.button(text=translate("menu.settings", locale), callback_data="settings:open")
    if include_admin:
        builder.button(text=translate("menu.admin_panel", locale), callback_data="admin:panel")
    builder.adjust(1)
    return builder.as_markup()


def connect_account_keyboard(locale: str = "vi") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=translate("welcome.connect_qr", locale), callback_data="auth:qr")
    builder.button(text=translate("welcome.connect_phone", locale), callback_data="auth:connect")
    builder.button(text=translate("welcome.connect_session", locale), callback_data="auth:session")
    builder.button(text=translate("welcome.open_api_help", locale), url="https://my.telegram.org")
    builder.adjust(1, 1, 1, 1)
    return builder.as_markup()

