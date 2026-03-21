"""Main menu handlers."""

from aiogram import F, Router
from aiogram.types import CallbackQuery

from teleflow.app.bot.keyboards.main_menu import build_main_menu_keyboard, connect_account_keyboard
from teleflow.app.config import get_settings
from teleflow.app.core.i18n import translate
from teleflow.app.db.session import AsyncSessionFactory
from teleflow.app.services.account_service import AccountService
from teleflow.app.services.auth_service import AuthService

router = Router()


@router.callback_query(F.data == "menu:main")
async def show_main_menu(callback: CallbackQuery) -> None:
    """Render the main menu."""

    locale = get_settings().default_language
    is_admin = bool(callback.from_user and callback.from_user.id in get_settings().admin_ids)
    async with AsyncSessionFactory() as session:
        auth_service = AuthService(session)
        user = await auth_service.get_or_create_user(
            telegram_bot_user_id=callback.from_user.id,
            username=callback.from_user.username,
            full_name=callback.from_user.full_name,
            language_code=locale,
        )
        account_service = AccountService(session)
        accounts = await account_service.list_accounts(user.id)

    reply_markup = (
        build_main_menu_keyboard(locale, include_admin=is_admin)
        if accounts
        else connect_account_keyboard(locale)
    )
    welcome_text = (
        translate("welcome.title", locale=locale)
        if accounts
        else translate("welcome.no_account", locale=locale)
    )
    await callback.message.edit_text(welcome_text, reply_markup=reply_markup)
    await callback.answer()

