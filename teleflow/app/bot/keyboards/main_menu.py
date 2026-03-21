"""Main menu keyboard builders."""

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from teleflow.app.core.i18n import translate


def main_menu_keyboard(locale: str = "vi") -> InlineKeyboardMarkup:
    return build_main_menu_keyboard(locale=locale, include_admin=False)


def build_main_menu_keyboard(locale: str = "vi", include_admin: bool = False) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=translate("menu.create_campaign", locale), callback_data="campaign:create")
    builder.button(text=translate("menu.manage_campaigns", locale), callback_data="campaign:list")
    builder.button(text=translate("menu.groups_topics", locale), callback_data="groups:browse")
    builder.button(text=translate("menu.plans_payments", locale), callback_data="billing:plans")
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

