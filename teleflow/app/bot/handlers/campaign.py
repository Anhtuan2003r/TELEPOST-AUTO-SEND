"""Campaign menu handlers."""

import asyncio
from pathlib import Path
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from teleflow.app.api.schemas.common import CampaignCreate
from teleflow.app.bot.keyboards.campaigns import (
    campaign_actions_keyboard,
    campaign_delete_confirm_keyboard,
    campaign_list_keyboard,
    campaign_schedule_keyboard,
    campaign_saved_keyboard,
    campaign_target_picker_keyboard,
    campaign_topic_picker_keyboard,
)
from teleflow.app.bot.keyboards.main_menu import build_main_menu_keyboard, connect_account_keyboard
from teleflow.app.bot.states.campaign_states import CampaignCreateStates
from teleflow.app.config import get_settings
from teleflow.app.core.i18n import translate
from teleflow.app.core.time import app_now, to_app_timezone
from teleflow.app.db.models.campaign import CampaignContentType
from teleflow.app.db.models.campaign_target import ChatType
from teleflow.app.db.session import AsyncSessionFactory
from teleflow.app.services.account_service import AccountService
from teleflow.app.services.auth_service import AuthService
from teleflow.app.services.campaign_service import CampaignService
from teleflow.app.services.execution_service import ExecutionService
from teleflow.app.services.target_service import TargetService
from datetime import datetime, timedelta

router = Router()
UPLOADS_DIR = Path("teleflow_data") / "uploads"
RUNNING_CAMPAIGNS: dict[int, asyncio.Event] = {}


def _stop_running_campaign_if_needed(campaign_id: int) -> bool:
    """Request stop for an in-memory running campaign if present."""

    cancel_event = RUNNING_CAMPAIGNS.get(campaign_id)
    if cancel_event is None:
        return False
    cancel_event.set()
    return True


def _map_dialog_type(raw_type: str) -> ChatType:
    lowered = (raw_type or "").lower()
    if "channel" in lowered:
        return ChatType.CHANNEL
    if "chat" in lowered:
        return ChatType.GROUP
    if "user" in lowered:
        return ChatType.PRIVATE
    return ChatType.GROUP


def _format_schedule_mode(mode: str) -> str:
    mapping = {
        "once": "Chạy một lần",
        "recurring": "Lặp định kỳ",
        "loop": "Loop liên tục",
    }
    return mapping.get(mode, mode)


def _format_campaign_status(status: str) -> str:
    mapping = {
        "draft": "Bản nháp",
        "scheduled": "Đã lên lịch",
        "running": "Đang chạy",
        "paused": "Tạm dừng",
        "completed": "Hoàn tất",
        "failed": "Lỗi",
        "archived": "Lưu trữ",
    }
    return mapping.get(status, status)


def _format_next_run(raw_value) -> str:
    if raw_value is None:
        return "Chưa có"
    if isinstance(raw_value, datetime):
        return raw_value.strftime("%d/%m/%Y %H:%M")
    return str(raw_value)


def _build_campaign_detail_text(campaign) -> str:
    target_count = len(campaign.targets)
    next_run = _format_next_run(campaign.schedule.next_run_at if campaign.schedule else None)
    schedule_mode = _format_schedule_mode(
        campaign.schedule_mode.value if hasattr(campaign.schedule_mode, "value") else str(campaign.schedule_mode)
    )
    status = _format_campaign_status(campaign.status.value if hasattr(campaign.status, "value") else str(campaign.status))

    if target_count == 0:
        next_step = "Bước tiếp theo: Chọn chat mục tiêu."
    elif campaign.schedule is None or not campaign.schedule.is_enabled:
        next_step = "Bước tiếp theo: Cài lịch chạy hoặc bấm Chạy ngay."
    else:
        next_step = "Chiến dịch đã sẵn sàng. Bạn có thể Chạy ngay hoặc chờ lịch."

    return (
        f"Chiến dịch #{campaign.id}\n"
        f"- Tiêu đề: {campaign.title}\n"
        f"- Trạng thái: {status}\n"
        f"- Target hiện có: {target_count}\n"
        f"- Lịch chạy: {schedule_mode}\n"
        f"- Lần chạy tiếp theo: {next_run}\n\n"
        f"{next_step}"
    )
def _format_schedule_mode(mode: str) -> str:
    mapping = {
        "once": "Chạy một lần",
        "recurring": "Lặp định kỳ",
        "loop": "Loop liên tục",
    }
    return mapping.get(mode, mode)


def _format_campaign_status(status: str) -> str:
    mapping = {
        "draft": "Bản nháp",
        "scheduled": "Đã lên lịch",
        "running": "Đang chạy",
        "paused": "Tạm dừng",
        "completed": "Hoàn tất",
        "failed": "Lỗi",
        "archived": "Lưu trữ",
    }
    return mapping.get(status, status)


def _format_next_run(raw_value) -> str:
    if raw_value is None:
        return "Chưa có"
    if isinstance(raw_value, datetime):
        return to_app_timezone(raw_value).strftime("%d/%m/%Y %H:%M")
    return str(raw_value)


def _build_campaign_detail_text(campaign) -> str:
    target_count = len(campaign.targets)
    next_run = _format_next_run(campaign.schedule.next_run_at if campaign.schedule else None)
    schedule_mode = _format_schedule_mode(
        campaign.schedule_mode.value if hasattr(campaign.schedule_mode, "value") else str(campaign.schedule_mode)
    )
    raw_status = campaign.status.value if hasattr(campaign.status, "value") else str(campaign.status)
    if raw_status == "running" and campaign.id not in RUNNING_CAMPAIGNS:
        raw_status = "paused"
    status = _format_campaign_status(raw_status)

    if target_count == 0:
        next_step = "Bước tiếp theo: Chọn nơi gửi."
    elif campaign.schedule is None or not campaign.schedule.is_enabled:
        next_step = "Bước tiếp theo: Cài lịch chạy hoặc bấm Chạy ngay."
    else:
        next_step = "Chiến dịch đã sẵn sàng. Bạn có thể chạy ngay hoặc chờ lịch."

    has_title = bool((campaign.title or "").strip())
    has_content = bool((campaign.message_text or "").strip() or (campaign.media_path or "").strip())
    has_targets = target_count > 0
    has_schedule = bool(campaign.schedule and campaign.schedule.is_enabled)

    completed_steps = sum([has_title, has_content, has_targets, has_schedule])
    progress_bar = "■" * completed_steps + "□" * (4 - completed_steps)
    checklist = (
        f"1. Tên: {'OK' if has_title else 'Chưa'}\n"
        f"2. Nội dung: {'OK' if has_content else 'Chưa'}\n"
        f"3. Nơi gửi: {'OK' if has_targets else 'Chưa'}\n"
        f"4. Lịch chạy: {'OK' if has_schedule else 'Chưa'}"
    )

    return (
        f"Chiến dịch #{campaign.id}\n"
        f"Tên: {campaign.title}\n\n"
        f"Tiến độ: {progress_bar} ({completed_steps}/4)\n"
        f"{checklist}\n\n"
        f"Trạng thái: {status}\n"
        f"Nơi gửi đã chọn: {target_count}\n"
        f"Lịch chạy: {schedule_mode}\n"
        f"Lần chạy tiếp theo: {next_run}\n\n"
        f"{next_step}"
    )


def _format_schedule_mode(mode: str) -> str:
    mapping = {
        "once": "🕐 Chạy một lần",
        "recurring": "🔁 Lặp định kỳ",
        "loop": "♾️ Loop liên tục",
    }
    return mapping.get(mode, mode)


def _format_campaign_status(status: str) -> str:
    mapping = {
        "draft": "📝 Bản nháp",
        "scheduled": "📅 Đã lên lịch",
        "running": "🚀 Đang chạy",
        "paused": "⏸️ Tạm dừng",
        "completed": "✅ Hoàn tất",
        "failed": "⚠️ Lỗi",
        "archived": "📦 Lưu trữ",
    }
    return mapping.get(status, status)


def _format_next_run(raw_value) -> str:
    if raw_value is None:
        return "Chưa có"
    if isinstance(raw_value, datetime):
        return to_app_timezone(raw_value).strftime("%d/%m/%Y %H:%M")
    return str(raw_value)


def _build_campaign_detail_text(campaign) -> str:
    target_count = len(campaign.targets)
    next_run = _format_next_run(campaign.schedule.next_run_at if campaign.schedule else None)
    schedule_mode = _format_schedule_mode(
        campaign.schedule_mode.value if hasattr(campaign.schedule_mode, "value") else str(campaign.schedule_mode)
    )
    status = _format_campaign_status(campaign.status.value if hasattr(campaign.status, "value") else str(campaign.status))

    has_title = bool((campaign.title or "").strip())
    has_content = bool((campaign.message_text or "").strip() or (campaign.media_path or "").strip())
    has_targets = target_count > 0
    has_schedule = bool(campaign.schedule and campaign.schedule.is_enabled)
    completed_steps = sum([has_title, has_content, has_targets, has_schedule])
    progress_bar = "■" * completed_steps + "□" * (4 - completed_steps)
    checklist = (
        f"1. Tên: {'✅ OK' if has_title else '⏳ Chưa'}\n"
        f"2. Nội dung: {'✅ OK' if has_content else '⏳ Chưa'}\n"
        f"3. Nơi gửi: {'✅ OK' if has_targets else '⏳ Chưa'}\n"
        f"4. Lịch chạy: {'✅ OK' if has_schedule else '⏳ Chưa'}"
    )

    if target_count == 0:
        next_step = "Bước tiếp theo: 🎯 Chọn nơi gửi."
    elif campaign.schedule is None or not campaign.schedule.is_enabled:
        next_step = "Bước tiếp theo: ⏰ Cài lịch chạy hoặc bấm ▶ Chạy ngay."
    else:
        next_step = "Chiến dịch đã sẵn sàng. Bạn có thể chạy ngay hoặc chờ lịch."

    return (
        f"📌 Chiến dịch #{campaign.id}\n"
        f"Tên: {campaign.title}\n\n"
        f"Tiến độ: {progress_bar} ({completed_steps}/4)\n"
        f"{checklist}\n\n"
        f"Trạng thái: {status}\n"
        f"Nơi gửi đã chọn: {target_count}\n"
        f"Lịch chạy: {schedule_mode}\n"
        f"Lần chạy tiếp theo: {next_run}\n\n"
        f"{next_step}"
    )


def _campaign_is_running(campaign) -> bool:
    return campaign.id in RUNNING_CAMPAIGNS


async def _run_campaign_in_background(
    *,
    bot,
    chat_id: int,
    message_id: int,
    campaign_id: int,
    locale: str,
    cancel_event: asyncio.Event,
) -> None:
    campaign = None
    run = None
    try:
        async with AsyncSessionFactory() as session:
            campaign_service = CampaignService(session)
            campaign = await campaign_service.get_campaign(campaign_id)
            if campaign is None or campaign.telegram_account is None:
                await bot.edit_message_text(
                    "Không tìm thấy chiến dịch hoặc tài khoản Telegram không hợp lệ.",
                    chat_id=chat_id,
                    message_id=message_id,
                    reply_markup=build_main_menu_keyboard(locale),
                )
                return

            account_service = AccountService(session)
            decrypted_session = await account_service.get_decrypted_session(campaign.telegram_account)
            run = await ExecutionService(session).run_campaign(
                campaign,
                decrypted_session,
                cancel_event=cancel_event,
            )
            campaign = await campaign_service.get_campaign(campaign_id)

        if cancel_event.is_set():
            await bot.edit_message_text(
                (
                    f"Đã dừng chiến dịch #{campaign_id}.\n\n"
                    f"- Đã gửi thành công: {run.success_count if run else 0}\n"
                    f"- Gửi lỗi: {run.failed_count if run else 0}"
                ),
                chat_id=chat_id,
                message_id=message_id,
                reply_markup=campaign_saved_keyboard(campaign_id, locale, is_running=False),
            )
            return

        if campaign is None or run is None:
            await bot.edit_message_text(
                "Không thể cập nhật kết quả chiến dịch.",
                chat_id=chat_id,
                message_id=message_id,
                reply_markup=build_main_menu_keyboard(locale),
            )
            return

        await bot.edit_message_text(
            (
                f"Đã chạy chiến dịch #{campaign.id} - {campaign.title}\n\n"
                f"- Tổng target: {run.total_targets}\n"
                f"- Gửi thành công: {run.success_count}\n"
                f"- Gửi lỗi: {run.failed_count}\n"
                f"- Trạng thái: {run.status.value}"
            ),
            chat_id=chat_id,
            message_id=message_id,
            reply_markup=campaign_saved_keyboard(campaign.id, locale, is_running=False),
        )
    finally:
        RUNNING_CAMPAIGNS.pop(campaign_id, None)


def _build_target_picker_text(
    *,
    locale: str,
    selected_indexes: set[int],
    selected_topics: dict[str, list[int]],
) -> str:
    _ = locale
    main_count = len(selected_indexes)
    topic_count = sum(len(indexes) for indexes in selected_topics.values())
    return (
        "Ch\u1ecdn chat m\u1ee5c ti\u00eau cho chi\u1ebfn d\u1ecbch.\n\n"
        "C\u00e1ch d\u00f9ng:\n"
        f"- Tick chat: g\u1eedi v\u00e0o chat ch\u00ednh/ch\u1ee7 \u0111\u1ec1 chung ({main_count} chat)\n"
        f"- B\u1ea5m 'Topic': ch\u1ecdn topic ri\u00eang ({topic_count} topic)\n"
        "- Khi b\u1ea5m 'Topic', bot s\u1ebd t\u1ef1 tick chat ch\u00ednh \u0111\u1ec3 tr\u00e1nh b\u1ecf s\u00f3t."
    )


def _build_topic_picker_text(
    *,
    locale: str,
    title: str,
    selected_topic_count: int,
    blocked_topic_count: int,
) -> str:
    _ = locale
    text = (
        f"Ch\u1ecdn topic cho nh\u00f3m: {title}\n\n"
        f"- \u0110\u00e3 ch\u1ecdn: {selected_topic_count} topic\n"
        "- Bot ch\u1ec9 hi\u1ec7n c\u00e1c topic \u0111ang m\u1edf/c\u00f3 th\u1ec3 ch\u1ecdn."
    )
    if blocked_topic_count:
        text += f"\n- \u0110\u00e3 \u1ea9n {blocked_topic_count} topic \u0111ang \u0111\u00f3ng ho\u1eb7c kh\u00f4ng d\u00f9ng \u0111\u01b0\u1ee3c."
    return text


async def _load_dialogs_for_user(
    *,
    telegram_user_id: int,
    username: str | None,
    full_name: str,
    locale: str,
) -> tuple[object | None, list[dict]]:
    async with AsyncSessionFactory() as session:
        auth_service = AuthService(session)
        user = await auth_service.get_or_create_user(
            telegram_bot_user_id=telegram_user_id,
            username=username,
            full_name=full_name,
            language_code=locale,
        )
        account_service = AccountService(session)
        accounts = await account_service.list_accounts(user.id)
        if not accounts:
            return None, []

        active_account = next((account for account in accounts if account.is_active), accounts[0])
        decrypted_session = await account_service.get_decrypted_session(active_account)
        dialogs = await TargetService().list_dialogs(active_account, decrypted_session, limit=30)
        return user, [dialog for dialog in dialogs if dialog.get("title")]


async def _open_next_forum_topic_picker(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    campaign_id: int,
    locale: str,
) -> bool:
    """Open the next forum chat topic step before final save."""

    state_data = await state.get_data()
    dialogs = state_data.get("campaign_target_dialogs") or []
    selected_indexes = sorted(state_data.get("campaign_selected_target_indexes") or [])
    reviewed_forums = set(state_data.get("campaign_topics_reviewed") or [])

    for chat_index in selected_indexes:
        if chat_index in reviewed_forums or chat_index >= len(dialogs):
            continue
        dialog = dialogs[chat_index]
        if not dialog.get("is_forum"):
            continue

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
            active_account = next((account for account in accounts if account.is_active), accounts[0]) if accounts else None
            if active_account is None:
                return False
            decrypted_session = await account_service.get_decrypted_session(active_account)
            topics = await TargetService().list_topics(active_account, decrypted_session, int(dialog["id"]))

        selectable_topics = [topic for topic in topics if topic.get("is_selectable", True)]
        blocked_topic_count = len(topics) - len(selectable_topics)
        reviewed_forums.add(chat_index)
        topics_cache = state_data.get("campaign_topics_cache") or {}
        topics_cache[str(chat_index)] = selectable_topics
        await state.update_data(
            campaign_current_topic_chat_index=chat_index,
            campaign_current_topics=selectable_topics,
            campaign_topics_cache=topics_cache,
            campaign_topics_reviewed=sorted(reviewed_forums),
        )
        selected_topic_indexes = set((state_data.get("campaign_selected_topics") or {}).get(str(chat_index), []))
        await callback.message.edit_text(
            _build_topic_picker_text(
                locale=locale,
                title=dialog["title"],
                selected_topic_count=len(selected_topic_indexes),
                blocked_topic_count=blocked_topic_count,
            )
            if selectable_topics
            else translate("campaign.create.no_topics_auto", locale=locale, title=dialog["title"]),
            reply_markup=campaign_topic_picker_keyboard(
                campaign_id=campaign_id,
                chat_index=chat_index,
                topics=selectable_topics,
                selected_topic_indexes=selected_topic_indexes,
                locale=locale,
            ),
        )
        return True

    return False


@router.callback_query(F.data == "campaign:create")
async def start_campaign_create(callback: CallbackQuery, state: FSMContext) -> None:
    """Start the basic campaign creation flow."""

    locale = get_settings().default_language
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

    if not accounts:
        await state.clear()
        await callback.message.edit_text(
            translate("welcome.no_account", locale=locale),
            reply_markup=connect_account_keyboard(locale),
        )
        await callback.answer()
        return

    await state.clear()
    await state.set_state(CampaignCreateStates.waiting_for_title)
    await callback.message.edit_text(
        "Bước 1/4: Nhập tên chiến dịch.\n\nĐặt một tên ngắn, dễ nhớ để sau này quản lý.",
        reply_markup=campaign_actions_keyboard(locale),
    )
    await callback.answer()


@router.callback_query(F.data == "campaign:list")
async def list_campaigns(callback: CallbackQuery) -> None:
    """List campaigns for the current user."""

    locale = get_settings().default_language
    async with AsyncSessionFactory() as session:
        auth_service = AuthService(session)
        user = await auth_service.get_or_create_user(
            telegram_bot_user_id=callback.from_user.id,
            username=callback.from_user.username,
            full_name=callback.from_user.full_name,
            language_code=locale,
        )
        campaigns = await CampaignService(session).list_campaigns(user.id)

    if not campaigns:
        await callback.message.edit_text(
            translate("campaign.manage.empty", locale=locale),
            reply_markup=build_main_menu_keyboard(
                locale,
                include_admin=bool(callback.from_user and callback.from_user.id in get_settings().admin_ids),
            ),
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        translate("campaign.manage.title", locale=locale),
        reply_markup=campaign_list_keyboard(
            [{"id": campaign.id, "title": campaign.title} for campaign in campaigns],
            locale,
        ),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("campaign:detail:"))
async def campaign_detail(callback: CallbackQuery) -> None:
    """Show a small campaign summary."""

    locale = get_settings().default_language
    campaign_id = int(callback.data.rsplit(":", 1)[1])
    async with AsyncSessionFactory() as session:
        campaign = await CampaignService(session).get_campaign(campaign_id)

    if campaign is None:
        await callback.answer(translate("campaign.create.target_not_found", locale=locale), show_alert=True)
        return

    await callback.message.edit_text(
        _build_campaign_detail_text(campaign),
        reply_markup=campaign_saved_keyboard(campaign.id, locale, is_running=_campaign_is_running(campaign)),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("campaign:editcontent:"))
async def edit_campaign_content(callback: CallbackQuery, state: FSMContext) -> None:
    """Prompt for editing campaign content."""

    locale = get_settings().default_language
    campaign_id = int(callback.data.rsplit(":", 1)[1])
    async with AsyncSessionFactory() as session:
        campaign = await CampaignService(session).get_campaign(campaign_id)

    if campaign is None:
        await callback.answer(translate("campaign.create.target_not_found", locale=locale), show_alert=True)
        return

    await state.clear()
    await state.update_data(edit_campaign_id=campaign_id)
    await state.set_state(CampaignCreateStates.waiting_for_edit_text)
    current_text = (campaign.message_text or "").strip() or "(đang trống)"
    await callback.message.edit_text(
        (
            f"Sửa nội dung cho chiến dịch #{campaign.id} - {campaign.title}\n\n"
            f"Nội dung hiện tại:\n{current_text}\n\n"
            "Hãy gửi nội dung mới."
        ),
        reply_markup=campaign_actions_keyboard(locale),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("campaign:edittitle:"))
async def edit_campaign_title(callback: CallbackQuery, state: FSMContext) -> None:
    """Prompt for editing campaign title."""

    locale = get_settings().default_language
    campaign_id = int(callback.data.rsplit(":", 1)[1])
    async with AsyncSessionFactory() as session:
        campaign = await CampaignService(session).get_campaign(campaign_id)

    if campaign is None:
        await callback.answer(translate("campaign.create.target_not_found", locale=locale), show_alert=True)
        return

    await state.clear()
    await state.update_data(edit_campaign_id=campaign_id)
    await state.set_state(CampaignCreateStates.waiting_for_edit_title)
    await callback.message.edit_text(
        (
            f"Sửa tên chiến dịch #{campaign.id}\n\n"
            f"Tên hiện tại: {campaign.title}\n\n"
            "Hãy gửi tên mới."
        ),
        reply_markup=campaign_actions_keyboard(locale),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("campaign:editmedia:"))
async def edit_campaign_media(callback: CallbackQuery, state: FSMContext) -> None:
    """Prompt for editing campaign media."""

    locale = get_settings().default_language
    campaign_id = int(callback.data.rsplit(":", 1)[1])
    async with AsyncSessionFactory() as session:
        campaign = await CampaignService(session).get_campaign(campaign_id)

    if campaign is None:
        await callback.answer(translate("campaign.create.target_not_found", locale=locale), show_alert=True)
        return

    await state.clear()
    await state.update_data(edit_campaign_id=campaign_id)
    await state.set_state(CampaignCreateStates.waiting_for_edit_media)
    current_media = campaign.media_path or "Chưa có media"
    await callback.message.edit_text(
        (
            f"Sửa media cho chiến dịch #{campaign.id} - {campaign.title}\n\n"
            f"Media hiện tại: {current_media}\n\n"
            "Hãy gửi ảnh hoặc video mới vào bot."
        ),
        reply_markup=campaign_actions_keyboard(locale),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("campaign:schedule:"))
async def open_campaign_schedule(callback: CallbackQuery, state: FSMContext) -> None:
    """Open per-campaign schedule settings."""

    locale = get_settings().default_language
    campaign_id = int(callback.data.rsplit(":", 1)[1])
    async with AsyncSessionFactory() as session:
        campaign = await CampaignService(session).get_campaign(campaign_id)

    if campaign is None:
        await callback.answer(translate("campaign.create.target_not_found", locale=locale), show_alert=True)
        return

    next_run = _format_next_run(campaign.schedule.next_run_at if campaign.schedule else None)
    schedule_mode = _format_schedule_mode(
        campaign.schedule_mode.value if hasattr(campaign.schedule_mode, "value") else str(campaign.schedule_mode)
    )
    await state.update_data(schedule_campaign_id=campaign_id)
    await callback.message.edit_text(
        (
            "B\u01b0\u1edbc 4/4: C\u00e0i l\u1ecbch ch\u1ea1y.\n\n"
            + translate(
                "campaign.schedule.summary",
                locale=locale,
                title=campaign.title,
                mode=schedule_mode,
                next_run=next_run,
                min_delay=str(campaign.min_delay_seconds),
                max_delay=str(campaign.max_delay_seconds),
            )
            + "\n\nCh\u1ecdn preset nhanh ho\u1eb7c t\u1ef1 nh\u1eadp n\u1ebfu b\u1ea1n mu\u1ed1n ch\u1ec9nh chi ti\u1ebft."
        ),
        reply_markup=campaign_schedule_keyboard(campaign_id, locale, section="main"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("campaign:run_legacy:"))
async def run_campaign_now(callback: CallbackQuery) -> None:
    """Run one campaign immediately."""

    locale = get_settings().default_language
    campaign_id = int(callback.data.rsplit(":", 1)[1])
    await callback.answer("Đang chạy chiến dịch...", show_alert=False)

    async with AsyncSessionFactory() as session:
        campaign_service = CampaignService(session)
        campaign = await campaign_service.get_campaign(campaign_id)
        if campaign is None:
            await callback.message.edit_text(
                "Không tìm thấy chiến dịch.",
                reply_markup=build_main_menu_keyboard(
                    locale,
                    include_admin=bool(callback.from_user and callback.from_user.id in get_settings().admin_ids),
                ),
            )
            return
        if not campaign.targets:
            await callback.message.edit_text(
                f"Chiến dịch #{campaign.id} chưa có target nào.\n\nHãy chọn chat mục tiêu trước khi chạy.",
                reply_markup=campaign_saved_keyboard(campaign.id, locale, is_running=_campaign_is_running(campaign)),
            )
            return
        if campaign.telegram_account is None:
            await callback.message.edit_text(
                "Chiến dịch chưa gắn tài khoản Telegram hợp lệ.",
                reply_markup=campaign_saved_keyboard(campaign.id, locale, is_running=_campaign_is_running(campaign)),
            )
            return

        await callback.message.edit_text(
            _build_campaign_detail_text(campaign),
            reply_markup=campaign_saved_keyboard(campaign.id, locale, is_running=True),
        )
        account_service = AccountService(session)
        decrypted_session = await account_service.get_decrypted_session(campaign.telegram_account)
        run = await ExecutionService(session).run_campaign(campaign, decrypted_session)

    await callback.message.edit_text(
        (
            f"Đã chạy chiến dịch #{campaign.id} - {campaign.title}\n\n"
            f"- Tổng target: {run.total_targets}\n"
            f"- Gửi thành công: {run.success_count}\n"
            f"- Gửi lỗi: {run.failed_count}\n"
            f"- Trạng thái: {run.status.value}\n\n"
            "Bạn có thể chỉnh target, cài lịch, hoặc chạy lại ngay."
        ),
        reply_markup=campaign_saved_keyboard(campaign_id, locale),
    )


@router.callback_query(F.data.startswith("campaign:running_legacy:"))
async def campaign_running_notice(callback: CallbackQuery) -> None:
    """Explain that the campaign is currently running."""

    await callback.answer("Chiến dịch đang chạy. Hãy chờ bot gửi xong lượt hiện tại.", show_alert=False)


@router.callback_query(F.data.startswith("campaign:run:"))
async def run_campaign_now(callback: CallbackQuery) -> None:
    """Run one campaign immediately in background."""

    locale = get_settings().default_language
    campaign_id = int(callback.data.rsplit(":", 1)[1])
    if campaign_id in RUNNING_CAMPAIGNS:
        await callback.answer("Chiến dịch này đang chạy rồi.", show_alert=False)
        return

    await callback.answer("Đang chạy chiến dịch...", show_alert=False)

    async with AsyncSessionFactory() as session:
        campaign_service = CampaignService(session)
        campaign = await campaign_service.get_campaign(campaign_id)
        if campaign is None:
            await callback.message.edit_text(
                "Không tìm thấy chiến dịch.",
                reply_markup=build_main_menu_keyboard(
                    locale,
                    include_admin=bool(callback.from_user and callback.from_user.id in get_settings().admin_ids),
                ),
            )
            return
        if not campaign.targets:
            await callback.message.edit_text(
                f"Chiến dịch #{campaign.id} chưa có target nào.\n\nHãy chọn chat mục tiêu trước khi chạy.",
                reply_markup=campaign_saved_keyboard(campaign.id, locale, is_running=_campaign_is_running(campaign)),
            )
            return
        if campaign.telegram_account is None:
            await callback.message.edit_text(
                "Chiến dịch chưa gắn tài khoản Telegram hợp lệ.",
                reply_markup=campaign_saved_keyboard(campaign.id, locale, is_running=_campaign_is_running(campaign)),
            )
            return

        await callback.message.edit_text(
            _build_campaign_detail_text(campaign),
            reply_markup=campaign_saved_keyboard(campaign.id, locale, is_running=True),
        )

    cancel_event = asyncio.Event()
    RUNNING_CAMPAIGNS[campaign_id] = cancel_event
    asyncio.create_task(
        _run_campaign_in_background(
            bot=callback.bot,
            chat_id=callback.message.chat.id,
            message_id=callback.message.message_id,
            campaign_id=campaign_id,
            locale=locale,
            cancel_event=cancel_event,
        )
    )


@router.callback_query(F.data.startswith("campaign:stop:"))
async def stop_running_campaign(callback: CallbackQuery) -> None:
    """Request stop for a currently running campaign."""

    campaign_id = int(callback.data.rsplit(":", 1)[1])
    cancel_event = RUNNING_CAMPAIGNS.get(campaign_id)
    if cancel_event is None:
        await callback.answer("Chiến dịch này hiện không chạy.", show_alert=False)
        return

    cancel_event.set()
    await callback.answer("Đang dừng chiến dịch...", show_alert=False)


@router.callback_query(F.data.startswith("campaign:deleteconfirm:"))
async def confirm_campaign_delete(callback: CallbackQuery) -> None:
    """Ask for explicit delete confirmation."""

    locale = get_settings().default_language
    campaign_id = int(callback.data.rsplit(":", 1)[1])
    async with AsyncSessionFactory() as session:
        campaign = await CampaignService(session).get_campaign(campaign_id)

    if campaign is None:
        await callback.answer(translate("campaign.create.target_not_found", locale=locale), show_alert=True)
        return

    await callback.message.edit_text(
        f"Bạn có chắc muốn xóa chiến dịch #{campaign.id} - {campaign.title}?\n\n"
        "Hành động này sẽ xóa cả target và lịch chạy đã lưu.",
        reply_markup=campaign_delete_confirm_keyboard(campaign_id, locale),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("campaign:delete:"))
async def delete_campaign(callback: CallbackQuery) -> None:
    """Delete a campaign then return to the campaign list."""

    locale = get_settings().default_language
    campaign_id = int(callback.data.rsplit(":", 1)[1])
    async with AsyncSessionFactory() as session:
        auth_service = AuthService(session)
        user = await auth_service.get_or_create_user(
            telegram_bot_user_id=callback.from_user.id,
            username=callback.from_user.username,
            full_name=callback.from_user.full_name,
            language_code=locale,
        )
        campaign_service = CampaignService(session)
        deleted = await campaign_service.delete_campaign(campaign_id)
        campaigns = await campaign_service.list_campaigns(user.id)

    if not deleted:
        await callback.answer("Không tìm thấy chiến dịch để xóa.", show_alert=True)
        return

    if not campaigns:
        await callback.message.edit_text(
            "Đã xóa chiến dịch. Hiện bạn chưa có campaign nào.",
            reply_markup=build_main_menu_keyboard(
                locale,
                include_admin=bool(callback.from_user and callback.from_user.id in get_settings().admin_ids),
            ),
        )
        await callback.answer("Đã xóa chiến dịch.")
        return

    await callback.message.edit_text(
        "Đã xóa chiến dịch. Đây là danh sách còn lại:",
        reply_markup=campaign_list_keyboard(
            [{"id": campaign.id, "title": campaign.title} for campaign in campaigns],
            locale,
        ),
    )
    await callback.answer("Đã xóa chiến dịch.")


@router.callback_query(F.data.startswith("campaign:schedulemode:"))
async def choose_campaign_schedule_mode(callback: CallbackQuery, state: FSMContext) -> None:
    """Choose a schedule mode for a campaign."""

    locale = get_settings().default_language
    _, _, campaign_id_raw, mode = callback.data.split(":")
    campaign_id = int(campaign_id_raw)
    await state.update_data(schedule_campaign_id=campaign_id)

    if mode == "once":
        await state.set_state(CampaignCreateStates.waiting_for_schedule_once)
        await callback.message.edit_text(
            translate("campaign.schedule.enter_once", locale=locale),
            reply_markup=campaign_schedule_keyboard(campaign_id, locale, section="once"),
        )
        await callback.answer()
        return

    if mode == "hourly":
        await state.set_state(CampaignCreateStates.waiting_for_schedule_hours)
        await callback.message.edit_text(
            "🧩 Bước 4/4: Chọn chu kỳ lặp.\n\nNhập theo dạng `15m`, `30m`, `2h`.\nVí dụ: `15m` hoặc `2h`.",
            reply_markup=campaign_schedule_keyboard(campaign_id, locale, section="hourly"),
        )
        await callback.answer()
        return

    if mode == "loop":
        await state.set_state(CampaignCreateStates.waiting_for_schedule_loop)
        await callback.message.edit_text(
            translate("campaign.schedule.enter_loop", locale=locale),
            reply_markup=campaign_schedule_keyboard(campaign_id, locale, section="loop"),
        )
        await callback.answer()
        return

    was_running = _stop_running_campaign_if_needed(campaign_id)
    async with AsyncSessionFactory() as session:
        campaign = await CampaignService(session).disable_schedule(campaign_id)
    await state.clear()
    await callback.message.edit_text(
        translate(
            "campaign.schedule.disabled",
            locale=locale,
            title=campaign.title if campaign else str(campaign_id),
        ),
        reply_markup=campaign_saved_keyboard(campaign_id, locale),
    )
    await callback.answer("Đã dừng chiến dịch đang chạy trước khi tắt lịch." if was_running else "")


@router.callback_query(F.data.startswith("campaign:schedulemenu:"))
async def open_campaign_schedule_section(callback: CallbackQuery, state: FSMContext) -> None:
    """Open a quick-preset schedule submenu."""

    locale = get_settings().default_language
    _, _, campaign_id_raw, section = callback.data.split(":")
    campaign_id = int(campaign_id_raw)
    await state.update_data(schedule_campaign_id=campaign_id)

    section_text = {
        "once": (
            "🧩 Bước 4/4: Chọn thời điểm chạy.\n\n"
            "- Dùng preset nếu muốn thao tác nhanh\n"
            "- Hoặc bấm 'Tự nhập thời gian' để nhập chính xác"
        ),
        "hourly": (
            "🧩 Bước 4/4: Chọn chu kỳ lặp.\n\n"
            "- Hỗ trợ cả phút và giờ\n"
            "- Ví dụ: 15 phút, 30 phút, 1 giờ, 3 giờ\n"
            "- Hoặc bấm 'Tự nhập phút/giờ' để tự chỉnh"
        ),
        "loop": (
            "🧩 Bước 4/4: Chọn tốc độ loop.\n\n"
            "- 'An toàn' phù hợp dùng lâu dài\n"
            "- 'Nhanh' chỉ nên dùng khi target ít và account ổn định\n"
            "- Hoặc bấm 'Tự nhập khoảng loop' để tự chỉnh"
        ),
    }
    await callback.message.edit_text(
        section_text.get(section, "🧩 Bước 4/4: Chọn cách cài lịch."),
        reply_markup=campaign_schedule_keyboard(campaign_id, locale, section=section),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("campaign:schedulepreset:"))
async def apply_campaign_schedule_preset(callback: CallbackQuery, state: FSMContext) -> None:
    """Apply a schedule preset without requiring manual input."""

    locale = get_settings().default_language
    _, _, campaign_id_raw, preset_type, preset_value = callback.data.split(":")
    campaign_id = int(campaign_id_raw)
    now = app_now()
    was_running = _stop_running_campaign_if_needed(campaign_id)

    async with AsyncSessionFactory() as session:
        campaign_service = CampaignService(session)
        campaign = None
        if preset_type == "once":
            if preset_value == "15m":
                campaign = await campaign_service.set_once_schedule(campaign_id, now + timedelta(minutes=15))
            elif preset_value == "1h":
                campaign = await campaign_service.set_once_schedule(campaign_id, now + timedelta(hours=1))
            elif preset_value == "today20":
                run_at = now.replace(hour=20, minute=0, second=0, microsecond=0)
                if run_at <= now:
                    run_at = run_at + timedelta(days=1)
                campaign = await campaign_service.set_once_schedule(campaign_id, run_at)
            elif preset_value == "tomorrow8":
                run_at = (now + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
                campaign = await campaign_service.set_once_schedule(campaign_id, run_at)
        elif preset_type == "hourly":
            if preset_value.endswith("m"):
                campaign = await campaign_service.set_recurring_schedule(
                    campaign_id,
                    int(preset_value[:-1]),
                    unit="minutes",
                )
            else:
                campaign = await campaign_service.set_recurring_schedule(
                    campaign_id,
                    int(preset_value[:-1]),
                    unit="hours",
                )
        elif preset_type == "loop":
            min_delay_raw, max_delay_raw = preset_value.split("-", 1)
            campaign = await campaign_service.set_loop_schedule(
                campaign_id,
                min_delay_seconds=int(min_delay_raw),
                max_delay_seconds=int(max_delay_raw),
            )

    await state.clear()
    if campaign is None:
        await callback.answer("Không thể lưu cấu hình lịch.", show_alert=True)
        return

    next_run = _format_next_run(campaign.schedule.next_run_at if campaign.schedule else None)
    schedule_mode = _format_schedule_mode(
        campaign.schedule_mode.value if hasattr(campaign.schedule_mode, "value") else str(campaign.schedule_mode)
    )
    await callback.message.edit_text(
        (
            "🧩 Bước 4/4: Cài lịch chạy.\n\n"
            + translate(
                "campaign.schedule.summary",
                locale=locale,
                title=campaign.title,
                mode=schedule_mode,
                next_run=next_run,
                min_delay=str(campaign.min_delay_seconds),
                max_delay=str(campaign.max_delay_seconds),
            )
            + "\n\nChọn preset nhanh hoặc tự nhập nếu bạn muốn chỉnh chi tiết."
        ),
        reply_markup=campaign_schedule_keyboard(campaign_id, locale, section="main"),
    )
    await callback.answer("Đã lưu cấu hình nhanh.")


@router.message(CampaignCreateStates.waiting_for_title)
async def receive_campaign_title(message: Message, state: FSMContext) -> None:
    """Collect campaign title and continue to message text."""

    locale = get_settings().default_language
    title = (message.text or "").strip()
    if len(title) < 2:
        await message.answer(
            translate("campaign.create.title_invalid", locale=locale),
            reply_markup=campaign_actions_keyboard(locale),
        )
        return

    await state.update_data(campaign_title=title)
    await state.set_state(CampaignCreateStates.waiting_for_text)
    await message.answer(
        f"Bước 2/4: Nhập nội dung tin nhắn.\n\nTên chiến dịch: {title}",
        reply_markup=campaign_actions_keyboard(locale),
    )


@router.message(CampaignCreateStates.waiting_for_text)
async def receive_campaign_text(message: Message, state: FSMContext) -> None:
    """Create a minimal draft campaign from title + text."""

    locale = get_settings().default_language
    message_text = (message.text or "").strip()
    if not message_text:
        await message.answer(
            translate("campaign.create.text_invalid", locale=locale),
            reply_markup=campaign_actions_keyboard(locale),
        )
        return

    state_data = await state.get_data()
    title = state_data.get("campaign_title") or translate("campaign.create.default_title", locale=locale)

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
            await state.clear()
            await message.answer(
                translate("welcome.no_account", locale=locale),
                reply_markup=connect_account_keyboard(locale),
            )
            return

        active_account = next((account for account in accounts if account.is_active), accounts[0])
        campaign_service = CampaignService(session)
        campaign = await campaign_service.create_campaign(
            user.id,
            CampaignCreate(
                telegram_account_id=active_account.id,
                title=title,
                message_text=message_text,
            ),
        )

    _user, dialogs = await _load_dialogs_for_user(
        telegram_user_id=message.from_user.id,
        username=message.from_user.username,
        full_name=message.from_user.full_name,
        locale=locale,
    )
    await state.clear()
    await state.update_data(
        campaign_target_dialogs=dialogs,
        campaign_target_campaign_id=campaign.id,
        campaign_target_page=0,
        campaign_selected_target_indexes=[],
        campaign_selected_topics={},
        campaign_topics_cache={},
        campaign_topics_reviewed=[],
    )
    await message.answer(
        (
            f"Đã tạo campaign #{campaign.id} - {campaign.title}\n\n"
            "Bước 3/4: Chọn chat mục tiêu.\n"
            "Sau khi chọn xong, bot sẽ đưa bạn sang bước cài lịch chạy."
        ),
        reply_markup=campaign_target_picker_keyboard(
            campaign_id=campaign.id,
            dialogs=dialogs,
            page=0,
            selected_indexes=set(),
            selected_topics={},
            locale=locale,
        ),
    )


@router.message(CampaignCreateStates.waiting_for_edit_text)
async def receive_campaign_edited_text(message: Message, state: FSMContext) -> None:
    """Save edited campaign content and return to campaign actions."""

    locale = get_settings().default_language
    new_text = (message.text or "").strip()
    if not new_text:
        await message.answer("📝 Nội dung mới không được để trống.", reply_markup=campaign_actions_keyboard(locale))
        return

    state_data = await state.get_data()
    campaign_id = state_data.get("edit_campaign_id")
    async with AsyncSessionFactory() as session:
        campaign = await CampaignService(session).update_message_text(campaign_id, new_text)

    await state.clear()
    if campaign is None:
        await message.answer("⚠️ Không tìm thấy chiến dịch để cập nhật.", reply_markup=build_main_menu_keyboard(locale))
        return

    await message.answer(
        (
            f"✅ Đã cập nhật nội dung cho chiến dịch #{campaign.id} - {campaign.title}\n\n"
            "Nội dung mới đã được lưu."
        ),
        reply_markup=campaign_saved_keyboard(campaign.id, locale, is_running=_campaign_is_running(campaign)),
    )


@router.message(CampaignCreateStates.waiting_for_edit_title)
async def receive_campaign_edited_title(message: Message, state: FSMContext) -> None:
    """Save edited campaign title."""

    locale = get_settings().default_language
    new_title = (message.text or "").strip()
    if len(new_title) < 2:
        await message.answer("✏️ Tên mới quá ngắn.", reply_markup=campaign_actions_keyboard(locale))
        return

    state_data = await state.get_data()
    campaign_id = state_data.get("edit_campaign_id")
    async with AsyncSessionFactory() as session:
        campaign = await CampaignService(session).update_title(campaign_id, new_title)

    await state.clear()
    if campaign is None:
        await message.answer("⚠️ Không tìm thấy chiến dịch để cập nhật.", reply_markup=build_main_menu_keyboard(locale))
        return

    await message.answer(
        (
            f"✅ Đã cập nhật tên chiến dịch #{campaign.id}\n\n"
            f"Tên mới: {campaign.title}"
        ),
        reply_markup=campaign_saved_keyboard(campaign.id, locale, is_running=_campaign_is_running(campaign)),
    )


@router.message(CampaignCreateStates.waiting_for_edit_media)
async def receive_campaign_edited_media(message: Message, state: FSMContext) -> None:
    """Save uploaded photo or video for a campaign."""

    locale = get_settings().default_language
    state_data = await state.get_data()
    campaign_id = state_data.get("edit_campaign_id")

    media = None
    suffix = ""
    content_type = None
    if message.photo:
        media = message.photo[-1]
        suffix = ".jpg"
        content_type = CampaignContentType.PHOTO
    elif message.video:
        media = message.video
        suffix = ".mp4"
        content_type = CampaignContentType.VIDEO

    if media is None or content_type is None:
        await message.answer("🖼 Hãy gửi ảnh hoặc video để cập nhật media.", reply_markup=campaign_actions_keyboard(locale))
        return

    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    destination = UPLOADS_DIR / f"campaign_{campaign_id}_{media.file_id}{suffix}"
    telegram_file = await message.bot.get_file(media.file_id)
    with destination.open("wb") as output_file:
        await message.bot.download_file(telegram_file.file_path, destination=output_file)

    async with AsyncSessionFactory() as session:
        campaign = await CampaignService(session).update_media(
            campaign_id,
            content_type=content_type,
            media_path=str(destination.resolve()),
            media_file_id=media.file_id,
        )

    await state.clear()
    if campaign is None:
        await message.answer("⚠️ Không tìm thấy chiến dịch để cập nhật media.", reply_markup=build_main_menu_keyboard(locale))
        return

    await message.answer(
        (
            f"✅ Đã cập nhật media cho chiến dịch #{campaign.id} - {campaign.title}\n\n"
            f"Loại media: {content_type.value}"
        ),
        reply_markup=campaign_saved_keyboard(campaign.id, locale, is_running=_campaign_is_running(campaign)),
    )


@router.callback_query(F.data.startswith("campaign:targets:"))
async def browse_campaign_targets(callback: CallbackQuery, state: FSMContext) -> None:
    """Show dialogs from the connected account for quick target selection."""

    locale = get_settings().default_language
    campaign_id = int(callback.data.rsplit(":", 1)[1])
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
        if not accounts:
            await callback.message.edit_text(
                translate("welcome.no_account", locale=locale),
                reply_markup=connect_account_keyboard(locale),
            )
            await callback.answer()
            return

        active_account = next((account for account in accounts if account.is_active), accounts[0])
        decrypted_session = await account_service.get_decrypted_session(active_account)
        dialogs = await TargetService().list_dialogs(active_account, decrypted_session, limit=30)
        campaign = await CampaignService(session).get_campaign(campaign_id)

    dialogs = [dialog for dialog in dialogs if dialog.get("title")]
    state_data = await state.get_data()
    previous_campaign_id = state_data.get("campaign_target_campaign_id")
    if previous_campaign_id != campaign_id:
        state_data = {}
    selected_indexes = set(state_data.get("campaign_selected_target_indexes") or [])
    selected_topics = state_data.get("campaign_selected_topics") or {}
    if campaign is not None and not selected_indexes and not selected_topics:
        for index, dialog in enumerate(dialogs):
            matching_targets = [target for target in campaign.targets if int(target.chat_id) == int(dialog["id"])]
            if any(target.topic_id is None for target in matching_targets):
                selected_indexes.add(index)
    await state.update_data(
        campaign_target_dialogs=dialogs,
        campaign_target_campaign_id=campaign_id,
        campaign_target_page=0,
        campaign_selected_target_indexes=sorted(selected_indexes),
        campaign_selected_topics=selected_topics,
    )
    await callback.message.edit_text(
        _build_target_picker_text(
            locale=locale,
            selected_indexes=selected_indexes,
            selected_topics=selected_topics,
        ),
        reply_markup=campaign_target_picker_keyboard(
            campaign_id=campaign_id,
            dialogs=dialogs,
            page=0,
            selected_indexes=selected_indexes,
            selected_topics=selected_topics,
            locale=locale,
        ),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("campaign:targetpage:"))
async def page_campaign_targets(callback: CallbackQuery, state: FSMContext) -> None:
    """Paginate available dialogs for target picking."""

    locale = get_settings().default_language
    _, _, campaign_id_raw, page_raw = callback.data.split(":")
    state_data = await state.get_data()
    dialogs = state_data.get("campaign_target_dialogs") or []
    selected_indexes = set(state_data.get("campaign_selected_target_indexes") or [])
    selected_topics = state_data.get("campaign_selected_topics") or {}
    page = int(page_raw)
    await state.update_data(campaign_target_page=page)
    await callback.message.edit_text(
        _build_target_picker_text(
            locale=locale,
            selected_indexes=selected_indexes,
            selected_topics=selected_topics,
        ),
        reply_markup=campaign_target_picker_keyboard(
            campaign_id=int(campaign_id_raw),
            dialogs=dialogs,
            page=page,
            selected_indexes=selected_indexes,
            selected_topics=selected_topics,
            locale=locale,
        ),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("campaign:targettoggle:"))
async def toggle_campaign_target(callback: CallbackQuery, state: FSMContext) -> None:
    """Toggle one chat in the multi-select target picker."""

    locale = get_settings().default_language
    _, _, campaign_id_raw, index_raw = callback.data.split(":")
    campaign_id = int(campaign_id_raw)
    index = int(index_raw)
    state_data = await state.get_data()
    dialogs = state_data.get("campaign_target_dialogs") or []
    selected_indexes = set(state_data.get("campaign_selected_target_indexes") or [])
    selected_topics = state_data.get("campaign_selected_topics") or {}
    if index >= len(dialogs):
        await callback.answer(translate("campaign.create.target_not_found", locale=locale), show_alert=True)
        return

    if index in selected_indexes:
        selected_indexes.remove(index)
    else:
        selected_indexes.add(index)
    page = state_data.get("campaign_target_page") or 0
    await state.update_data(campaign_selected_target_indexes=sorted(selected_indexes))
    await callback.message.edit_text(
        _build_target_picker_text(
            locale=locale,
            selected_indexes=selected_indexes,
            selected_topics=selected_topics,
        ),
        reply_markup=campaign_target_picker_keyboard(
            campaign_id=campaign_id,
            dialogs=dialogs,
            page=page,
            selected_indexes=selected_indexes,
            selected_topics=selected_topics,
            locale=locale,
        ),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("campaign:topics:"))
async def browse_campaign_topics(callback: CallbackQuery, state: FSMContext) -> None:
    """Show forum topics for a selected chat if available."""

    locale = get_settings().default_language
    _, _, campaign_id_raw, index_raw = callback.data.split(":")
    campaign_id = int(campaign_id_raw)
    chat_index = int(index_raw)
    state_data = await state.get_data()
    dialogs = state_data.get("campaign_target_dialogs") or []
    selected_indexes = set(state_data.get("campaign_selected_target_indexes") or [])
    if chat_index >= len(dialogs):
        await callback.answer(translate("campaign.create.target_not_found", locale=locale), show_alert=True)
        return

    dialog = dialogs[chat_index]
    selected_indexes.add(chat_index)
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
        active_account = next((account for account in accounts if account.is_active), accounts[0]) if accounts else None
        if active_account is None:
            await callback.answer(translate("welcome.no_account", locale=locale), show_alert=True)
            return
        decrypted_session = await account_service.get_decrypted_session(active_account)
        topics = await TargetService().list_topics(active_account, decrypted_session, int(dialog["id"]))

    selectable_topics = [topic for topic in topics if topic.get("is_selectable", True)]
    blocked_topic_count = len(topics) - len(selectable_topics)
    selected_topic_indexes = set((state_data.get("campaign_selected_topics") or {}).get(str(chat_index), []))
    topics_cache = state_data.get("campaign_topics_cache") or {}
    topics_cache[str(chat_index)] = selectable_topics
    reviewed_forums = set(state_data.get("campaign_topics_reviewed") or [])
    reviewed_forums.add(chat_index)
    await state.update_data(
        campaign_selected_target_indexes=sorted(selected_indexes),
        campaign_current_topic_chat_index=chat_index,
        campaign_current_topics=selectable_topics,
        campaign_topics_cache=topics_cache,
        campaign_topics_reviewed=sorted(reviewed_forums),
    )
    await callback.message.edit_text(
        _build_topic_picker_text(
            locale=locale,
            title=dialog["title"],
            selected_topic_count=len(selected_topic_indexes),
            blocked_topic_count=blocked_topic_count,
        )
        if selectable_topics
        else translate("campaign.create.no_topics_auto", locale=locale, title=dialog["title"]),
        reply_markup=campaign_topic_picker_keyboard(
            campaign_id=campaign_id,
            chat_index=chat_index,
            topics=selectable_topics,
            selected_topic_indexes=selected_topic_indexes,
            locale=locale,
        ),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("campaign:topictoggle:"))
async def toggle_campaign_topic(callback: CallbackQuery, state: FSMContext) -> None:
    """Toggle one topic in the topic picker."""

    locale = get_settings().default_language
    _, _, campaign_id_raw, chat_index_raw, topic_index_raw = callback.data.split(":")
    campaign_id = int(campaign_id_raw)
    chat_index = int(chat_index_raw)
    topic_index = int(topic_index_raw)
    state_data = await state.get_data()
    topics = state_data.get("campaign_current_topics") or []
    selected_topics = state_data.get("campaign_selected_topics") or {}
    selected_topic_indexes = set(selected_topics.get(str(chat_index), []))
    if topic_index >= len(topics):
        await callback.answer(translate("campaign.create.topic_not_found", locale=locale), show_alert=True)
        return

    if topic_index in selected_topic_indexes:
        selected_topic_indexes.remove(topic_index)
    else:
        selected_topic_indexes.add(topic_index)
    selected_topics[str(chat_index)] = sorted(selected_topic_indexes)
    await state.update_data(campaign_selected_topics=selected_topics)
    dialogs = state_data.get("campaign_target_dialogs") or []
    dialog_title = dialogs[chat_index]["title"] if chat_index < len(dialogs) else translate("campaign.create.topics_button", locale)
    await callback.message.edit_text(
        _build_topic_picker_text(
            locale=locale,
            title=dialog_title,
            selected_topic_count=len(selected_topic_indexes),
            blocked_topic_count=0,
        ),
        reply_markup=campaign_topic_picker_keyboard(
            campaign_id=campaign_id,
            chat_index=chat_index,
            topics=topics,
            selected_topic_indexes=selected_topic_indexes,
            locale=locale,
        ),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("campaign:topicsdone:"))
async def finish_campaign_topics(callback: CallbackQuery, state: FSMContext) -> None:
    """Return from topic picker back to chat picker."""

    locale = get_settings().default_language
    _, _, campaign_id_raw, _chat_index_raw = callback.data.split(":")
    campaign_id = int(campaign_id_raw)
    opened_next = await _open_next_forum_topic_picker(
        callback,
        state,
        campaign_id=campaign_id,
        locale=locale,
    )
    if not opened_next:
        state_data = await state.get_data()
        dialogs = state_data.get("campaign_target_dialogs") or []
        selected_indexes = set(state_data.get("campaign_selected_target_indexes") or [])
        selected_topics = state_data.get("campaign_selected_topics") or {}
        page = state_data.get("campaign_target_page") or 0
        await callback.message.edit_text(
            _build_target_picker_text(
                locale=locale,
                selected_indexes=selected_indexes,
                selected_topics=selected_topics,
            ),
            reply_markup=campaign_target_picker_keyboard(
                campaign_id=campaign_id,
                dialogs=dialogs,
                page=page,
                selected_indexes=selected_indexes,
                selected_topics=selected_topics,
                locale=locale,
            ),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("campaign:targetdone:"))
async def finish_campaign_targets(callback: CallbackQuery, state: FSMContext) -> None:
    """Persist all selected chats and selected topics to the campaign."""

    locale = get_settings().default_language
    _, _, campaign_id_raw = callback.data.split(":")
    campaign_id = int(campaign_id_raw)
    state_data = await state.get_data()
    dialogs = state_data.get("campaign_target_dialogs") or []
    selected_indexes = set(state_data.get("campaign_selected_target_indexes") or [])
    selected_topics = state_data.get("campaign_selected_topics") or {}
    if not selected_indexes and not any(selected_topics.values()):
        await callback.answer(translate("campaign.create.no_targets_selected", locale=locale), show_alert=True)
        return

    opened_next = await _open_next_forum_topic_picker(
        callback,
        state,
        campaign_id=campaign_id,
        locale=locale,
    )
    if opened_next:
        await callback.answer()
        return

    async with AsyncSessionFactory() as session:
        campaign_service = CampaignService(session)
        target_payloads: list[dict] = []
        seen_targets: set[tuple[int, int | None]] = set()
        for index in sorted(selected_indexes):
            if index >= len(dialogs):
                continue
            dialog = dialogs[index]
            target_key = (int(dialog["id"]), None)
            if target_key in seen_targets:
                continue
            seen_targets.add(target_key)
            target_payloads.append(
                {
                    "chat_id": int(dialog["id"]),
                    "chat_title": str(dialog["title"]),
                    "chat_type": _map_dialog_type(str(dialog.get("type", ""))),
                }
            )

        for chat_index_raw, topic_indexes in selected_topics.items():
            index = int(chat_index_raw)
            if index >= len(dialogs):
                continue
            dialog = dialogs[index]
            topics = state_data.get("campaign_topics_cache", {}).get(str(index), [])
            for topic_index in topic_indexes:
                if topic_index >= len(topics):
                    continue
                topic = topics[topic_index]
                target_key = (int(dialog["id"]), int(topic["id"]))
                if target_key in seen_targets:
                    continue
                seen_targets.add(target_key)
                target_payloads.append(
                    {
                        "chat_id": int(dialog["id"]),
                        "chat_title": str(dialog["title"]),
                        "chat_type": ChatType.FORUM_TOPIC,
                        "topic_id": int(topic["id"]),
                        "topic_title": str(topic["title"]),
                    }
                )
        campaign = await campaign_service.replace_targets(campaign_id, target_payloads)

    await state.clear()
    await state.update_data(schedule_campaign_id=campaign_id)
    next_run = _format_next_run(campaign.schedule.next_run_at if campaign and campaign.schedule else None)
    schedule_mode = _format_schedule_mode(
        campaign.schedule_mode.value if campaign and hasattr(campaign.schedule_mode, "value") else "-"
    )
    await callback.message.edit_text(
        translate(
            "campaign.schedule.summary",
            locale=locale,
            title=campaign.title if campaign else str(campaign_id),
            mode=schedule_mode,
            next_run=next_run,
            min_delay=str(campaign.min_delay_seconds if campaign else 0),
            max_delay=str(campaign.max_delay_seconds if campaign else 0),
        ),
        reply_markup=campaign_schedule_keyboard(campaign_id, locale, section="main"),
    )
    await callback.answer()


@router.message(CampaignCreateStates.waiting_for_schedule_once)
async def receive_campaign_once_schedule(message: Message, state: FSMContext) -> None:
    """Store a one-time run datetime for a campaign."""

    locale = get_settings().default_language
    state_data = await state.get_data()
    campaign_id = state_data.get("schedule_campaign_id")
    _stop_running_campaign_if_needed(campaign_id)
    try:
        run_at = datetime.strptime((message.text or "").strip(), "%Y-%m-%d %H:%M").replace(
            tzinfo=app_now().tzinfo
        )
    except ValueError:
        await message.answer(translate("campaign.schedule.invalid_once", locale=locale))
        return

    async with AsyncSessionFactory() as session:
        campaign = await CampaignService(session).set_once_schedule(campaign_id, run_at)
    await state.clear()
    next_run = _format_next_run(campaign.schedule.next_run_at if campaign and campaign.schedule else None)
    schedule_mode = _format_schedule_mode(
        campaign.schedule_mode.value if campaign and hasattr(campaign.schedule_mode, "value") else "-"
    )
    await message.answer(
        translate(
            "campaign.schedule.summary",
            locale=locale,
            title=campaign.title if campaign else str(campaign_id),
            mode=schedule_mode,
            next_run=next_run,
            min_delay=str(campaign.min_delay_seconds if campaign else 0),
            max_delay=str(campaign.max_delay_seconds if campaign else 0),
        ),
        reply_markup=campaign_schedule_keyboard(campaign_id, locale, section="main"),
    )


@router.message(CampaignCreateStates.waiting_for_schedule_hours)
async def receive_campaign_hourly_schedule(message: Message, state: FSMContext) -> None:
    """Store recurring-hour schedule for a campaign."""

    locale = get_settings().default_language
    state_data = await state.get_data()
    campaign_id = state_data.get("schedule_campaign_id")
    _stop_running_campaign_if_needed(campaign_id)
    raw_value = (message.text or "").strip()
    unit = None
    interval_value = 0
    if raw_value.endswith(("m", "M")) and raw_value[:-1].strip().isdigit():
        unit = "minutes"
        interval_value = int(raw_value[:-1].strip())
    elif raw_value.endswith(("h", "H")) and raw_value[:-1].strip().isdigit():
        unit = "hours"
        interval_value = int(raw_value[:-1].strip())
    elif raw_value.isdigit():
        unit = "hours"
        interval_value = int(raw_value)

    if unit is None or interval_value <= 0:
        await message.answer("⚠️ Giá trị không hợp lệ. Hãy nhập theo dạng `15m`, `30m`, `2h`.")
        return

    async with AsyncSessionFactory() as session:
        campaign = await CampaignService(session).set_recurring_schedule(
            campaign_id,
            interval_value,
            unit=unit,
        )
    await state.clear()
    next_run = _format_next_run(campaign.schedule.next_run_at if campaign and campaign.schedule else None)
    schedule_mode = _format_schedule_mode(
        campaign.schedule_mode.value if campaign and hasattr(campaign.schedule_mode, "value") else "-"
    )
    await message.answer(
        translate(
            "campaign.schedule.summary",
            locale=locale,
            title=campaign.title if campaign else str(campaign_id),
            mode=schedule_mode,
            next_run=next_run,
            min_delay=str(campaign.min_delay_seconds if campaign else 0),
            max_delay=str(campaign.max_delay_seconds if campaign else 0),
        ),
        reply_markup=campaign_schedule_keyboard(campaign_id, locale, section="main"),
    )


@router.message(CampaignCreateStates.waiting_for_schedule_loop)
async def receive_campaign_loop_schedule(message: Message, state: FSMContext) -> None:
    """Store loop delay range for a campaign."""

    locale = get_settings().default_language
    state_data = await state.get_data()
    campaign_id = state_data.get("schedule_campaign_id")
    _stop_running_campaign_if_needed(campaign_id)
    raw_value = (message.text or "").strip()
    try:
        min_delay_raw, max_delay_raw = raw_value.split("-", 1)
        min_delay = int(min_delay_raw.strip())
        max_delay = int(max_delay_raw.strip())
    except Exception:
        await message.answer(translate("campaign.schedule.invalid_loop", locale=locale))
        return
    if min_delay <= 0 or max_delay <= 0 or min_delay > max_delay:
        await message.answer(translate("campaign.schedule.invalid_loop", locale=locale))
        return

    async with AsyncSessionFactory() as session:
        campaign = await CampaignService(session).set_loop_schedule(
            campaign_id,
            min_delay_seconds=min_delay,
            max_delay_seconds=max_delay,
        )
    await state.clear()
    next_run = _format_next_run(campaign.schedule.next_run_at if campaign and campaign.schedule else None)
    schedule_mode = _format_schedule_mode(
        campaign.schedule_mode.value if campaign and hasattr(campaign.schedule_mode, "value") else "-"
    )
    await message.answer(
        translate(
            "campaign.schedule.summary",
            locale=locale,
            title=campaign.title if campaign else str(campaign_id),
            mode=schedule_mode,
            next_run=next_run,
            min_delay=str(campaign.min_delay_seconds if campaign else 0),
            max_delay=str(campaign.max_delay_seconds if campaign else 0),
        ),
        reply_markup=campaign_schedule_keyboard(campaign_id, locale, section="main"),
    )
