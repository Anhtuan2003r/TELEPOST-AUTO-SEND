"""Start and bootstrap handlers."""

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from teleflow.app.bot.keyboards.main_menu import build_main_menu_keyboard, connect_account_keyboard
from teleflow.app.config import get_settings
from teleflow.app.core.i18n import translate
from teleflow.app.db.session import AsyncSessionFactory
from teleflow.app.services.account_service import AccountService
from teleflow.app.services.auth_service import AuthService

router = Router()


@router.message(CommandStart())
async def start_command(message: Message) -> None:
    """Entry point for the bot."""

    locale = get_settings().default_language
    is_admin = bool(message.from_user and message.from_user.id in get_settings().admin_ids)
    async with AsyncSessionFactory() as session:
        auth_service = AuthService(session)
        user = await auth_service.get_or_create_user(
            telegram_bot_user_id=message.from_user.id,
            username=message.from_user.username,
            full_name=message.from_user.full_name,
            language_code=locale,
        )
        account_service = AccountService(session)
        accounts = await account_service.list_accounts(user.id)

    if not accounts:
        await message.answer(
            translate("welcome.no_account", locale=locale),
            reply_markup=connect_account_keyboard(locale),
        )
        return

    await message.answer(
        translate("welcome.title", locale=locale),
        reply_markup=build_main_menu_keyboard(locale, include_admin=is_admin),
    )
