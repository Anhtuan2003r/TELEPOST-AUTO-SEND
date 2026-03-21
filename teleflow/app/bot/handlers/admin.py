"""Admin panel handlers."""

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from teleflow.app.bot.keyboards.admin import admin_panel_keyboard
from teleflow.app.bot.keyboards.main_menu import build_main_menu_keyboard
from teleflow.app.bot.states.admin_states import AdminStates
from teleflow.app.config import get_settings
from teleflow.app.core.i18n import translate
from teleflow.app.db.session import AsyncSessionFactory
from teleflow.app.services.admin_service import AdminService
from teleflow.app.services.notification_service import NotificationService

router = Router()


def _is_admin(telegram_user_id: int) -> bool:
    return telegram_user_id in get_settings().admin_ids


@router.callback_query(F.data == "admin:panel")
async def open_admin_panel(callback: CallbackQuery) -> None:
    locale = get_settings().default_language
    if not _is_admin(callback.from_user.id):
        await callback.answer(translate("admin.forbidden", locale=locale), show_alert=True)
        return
    await callback.message.edit_text(
        translate("admin.title", locale=locale),
        reply_markup=admin_panel_keyboard(locale),
    )
    await callback.answer()


@router.callback_query(F.data == "admin:broadcast")
async def start_broadcast(callback: CallbackQuery, state: FSMContext) -> None:
    locale = get_settings().default_language
    if not _is_admin(callback.from_user.id):
        await callback.answer(translate("admin.forbidden", locale=locale), show_alert=True)
        return
    await state.set_state(AdminStates.waiting_for_broadcast_message)
    await callback.message.edit_text(translate("admin.enter_message", locale=locale))
    await callback.answer()


@router.callback_query(F.data == "admin:stats")
async def show_admin_stats(callback: CallbackQuery) -> None:
    locale = get_settings().default_language
    if not _is_admin(callback.from_user.id):
        await callback.answer(translate("admin.forbidden", locale=locale), show_alert=True)
        return
    async with AsyncSessionFactory() as session:
        admin_service = AdminService(session)
        stats = await admin_service.get_basic_stats()
    await callback.message.edit_text(
        translate(
            "admin.stats_summary",
            locale=locale,
            total_users=str(stats["total_users"]),
            admin_users=str(stats["admin_users"]),
        ),
        reply_markup=admin_panel_keyboard(locale),
    )
    await callback.answer()


@router.message(AdminStates.waiting_for_broadcast_message)
async def submit_broadcast(message: Message, state: FSMContext) -> None:
    locale = get_settings().default_language
    if not _is_admin(message.from_user.id):
        await message.answer(translate("admin.forbidden", locale=locale))
        await state.clear()
        return

    async with AsyncSessionFactory() as session:
        admin_service = AdminService(session)
        notification_service = NotificationService()
        user_ids = await admin_service.list_broadcast_targets()
        sent_count = await notification_service.broadcast(message.bot, user_ids, message.text or "")

    await state.clear()
    await message.answer(
        translate("admin.broadcast_done", locale=locale, sent_count=str(sent_count)),
        reply_markup=build_main_menu_keyboard(locale, include_admin=True),
    )
