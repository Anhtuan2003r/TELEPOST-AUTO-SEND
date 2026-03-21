"""Authentication keyboards."""

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from teleflow.app.core.i18n import translate


def auth_intro_keyboard(locale: str = "vi") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=translate("auth.open_my_telegram", locale), url="https://my.telegram.org")
    builder.button(text=translate("auth.have_api", locale), callback_data="auth:have_api")
    builder.button(text=translate("auth.use_qr_login", locale), callback_data="auth:qr")
    builder.button(text=translate("auth.use_session_string", locale), callback_data="auth:session")
    builder.button(text=translate("menu.back", locale), callback_data="menu:main")
    builder.adjust(1)
    return builder.as_markup()


def otp_actions_keyboard(locale: str = "vi") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=translate("auth.resend_code", locale), callback_data="auth:resend_code")
    builder.button(text=translate("auth.restart_flow", locale), callback_data="auth:connect")
    builder.adjust(1)
    return builder.as_markup()


def qr_actions_keyboard(qr_url: str, locale: str = "vi") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=translate("auth.open_qr_link", locale), url=qr_url)
    builder.button(text=translate("auth.check_qr_status", locale), callback_data="auth:qr_check")
    builder.button(text=translate("auth.refresh_qr", locale), callback_data="auth:qr_refresh")
    builder.button(text=translate("auth.restart_flow", locale), callback_data="auth:connect")
    builder.adjust(1)
    return builder.as_markup()
