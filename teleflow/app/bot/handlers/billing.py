"""Billing handlers placeholder."""

from aiogram import F, Router
from aiogram.types import CallbackQuery

from teleflow.app.config import get_settings
from teleflow.app.core.i18n import translate

router = Router()


@router.callback_query(F.data == "billing:plans")
async def billing_plans(callback: CallbackQuery) -> None:
    locale = get_settings().default_language
    await callback.message.edit_text(
        f"{translate('billing.title', locale=locale)}\n\n{translate('billing.guide', locale=locale)}"
    )
    await callback.answer()
