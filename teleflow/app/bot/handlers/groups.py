"""Group/topic browser and auto-join handlers."""

import asyncio
import os
import re

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import func, select

from teleflow.app.bot.keyboards.groups import groups_browser_keyboard
from teleflow.app.bot.states.groups_states import GroupsStates
from teleflow.app.config import get_settings
from teleflow.app.core.i18n import translate
from teleflow.app.db.models.discovered_group import DiscoveredGroup
from teleflow.app.db.models.telegram_account import TelegramAccount
from teleflow.app.db.session import AsyncSessionFactory


class AutoMarketingStates(StatesGroup):
    waiting_for_spam_message = State()


router = Router()


@router.callback_query(F.data == "groups:browse")
async def browse_groups(callback: CallbackQuery) -> None:
    locale = get_settings().default_language
    await callback.message.edit_text(
        f"{translate('groups.title', locale=locale)}\n\n{translate('groups.guide', locale=locale)}",
        reply_markup=groups_browser_keyboard(locale),
    )
    await callback.answer()


@router.callback_query(F.data == "groups:dashboard")
async def open_discovery_dashboard(callback: CallbackQuery) -> None:
    is_running = get_settings().discovery_is_running
    keywords = get_settings().search_keywords

    status_text = "DANG CHAY CAO LINK" if is_running else "DA TAT"
    text = (
        "**BANG DIEU KHIEN AUTO-QUET NHOM**\n\n"
        f"**Trang thai hoat dong:** {status_text}\n"
        f"**Tu khoa muc tieu:** `{keywords}`\n\n"
        "*(He thong se phan tan link tim duoc cho dan clone join tap the. "
        "Chi can an Bat, bot se cao 5-10 phut 1 dot cho den khi ban Tat.)*"
    )

    from teleflow.app.bot.keyboards.groups import discovery_dashboard_keyboard

    await callback.message.edit_text(text, reply_markup=discovery_dashboard_keyboard(is_running, "vi"))
    await callback.answer()


@router.callback_query(F.data == "groups:toggle_discovery")
async def toggle_discovery(callback: CallbackQuery) -> None:
    current = get_settings().discovery_is_running
    new_state = not current
    get_settings().discovery_is_running = new_state

    env_path = os.path.join(os.getcwd(), ".env")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as file:
            content = file.read()

        str_val = "True" if new_state else "False"
        if "DISCOVERY_IS_RUNNING=" in content:
            content = re.sub(
                r"^DISCOVERY_IS_RUNNING=.*$",
                f'DISCOVERY_IS_RUNNING="{str_val}"',
                content,
                flags=re.MULTILINE,
            )
        else:
            content += f'\nDISCOVERY_IS_RUNNING="{str_val}"\n'

        with open(env_path, "w", encoding="utf-8") as file:
            file.write(content)

    await open_discovery_dashboard(callback)

    if new_state:
        from teleflow.app.services.auto_discovery_service import run_auto_discovery_cycle

        asyncio.create_task(run_auto_discovery_cycle())
        await callback.message.answer(
            "Da bat cao ngam. Dang tien hanh quet dot dau tien ngay lap tuc. Kiem tra terminal de xem log."
        )


@router.callback_query(F.data == "groups:set_keywords")
async def ask_for_search_keywords(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(GroupsStates.waiting_for_search_keywords)
    instructions = (
        "**Cap nhat tu khoa tim nhom**\n\n"
        "Vui long gui danh sach tu khoa moi, phan cach bang dau phay. Vi du: `memecoin, crypto`.\n"
    )
    await callback.message.edit_text(instructions)
    await callback.answer()


@router.message(GroupsStates.waiting_for_search_keywords)
async def process_search_keywords_new(message: Message, state: FSMContext) -> None:
    await state.clear()
    text = (message.text or "").strip()
    if not text:
        await message.answer("Loi: ban chua nhap noi dung.")
        return

    get_settings().search_keywords = text

    env_path = os.path.join(os.getcwd(), ".env")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as file:
            content = file.read()

        escaped_text = text.replace("\n", "\\n")
        if "SEARCH_KEYWORDS=" in content:
            content = re.sub(
                r"^SEARCH_KEYWORDS=.*$",
                f'SEARCH_KEYWORDS="{escaped_text}"',
                content,
                flags=re.MULTILINE,
            )
        else:
            content += f'\nSEARCH_KEYWORDS="{escaped_text}"\n'

        with open(env_path, "w", encoding="utf-8") as file:
            file.write(content)

    class FakeCallbackMessage:
        async def edit_text(self, text: str, reply_markup=None):
            await message.answer(text, reply_markup=reply_markup)

    class FakeCallback:
        def __init__(self) -> None:
            self.message = FakeCallbackMessage()

        async def answer(self) -> None:
            return

    await open_discovery_dashboard(FakeCallback())


@router.callback_query(F.data == "groups:set_spam")
async def ask_for_spam_message(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AutoMarketingStates.waiting_for_spam_message)
    current_msg = get_settings().spam_message

    instructions = (
        "**Thiet lap loi chao (spam message)**\n\n"
        f"**Noi dung hien tai:**\n`{current_msg}`\n\n"
        "Vui long gui tin nhan chua noi dung moi ma dan clone se gui vao cac nhom.\n"
        "*(Nhap thang noi dung moi vao khung chat ben duoi.)*"
    )
    await callback.message.edit_text(instructions)
    await callback.answer()


@router.message(AutoMarketingStates.waiting_for_spam_message)
async def process_spam_message(message: Message, state: FSMContext) -> None:
    await state.clear()
    text = (message.text or "").strip()
    if not text:
        await message.answer("Loi: ban chua nhap noi dung.")
        return

    get_settings().spam_message = text

    env_path = os.path.join(os.getcwd(), ".env")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as file:
            content = file.read()

        escaped_text = text.replace("\n", "\\n")
        if "SPAM_MESSAGE=" in content:
            content = re.sub(
                r"^SPAM_MESSAGE=.*$",
                f'SPAM_MESSAGE="{escaped_text}"',
                content,
                flags=re.MULTILINE,
            )
        else:
            content += f'\nSPAM_MESSAGE="{escaped_text}"\n'

        with open(env_path, "w", encoding="utf-8") as file:
            file.write(content)

    await message.answer(
        "Da cap nhat loi chao thanh cong.\n"
        "Toan bo clone se tu dong dung noi dung nay cho cac lan rai thinh tiep theo.\n\n"
        f"`{text}`"
    )


@router.callback_query(F.data == "groups:stats")
async def show_auto_marketing_stats(callback: CallbackQuery) -> None:
    async with AsyncSessionFactory() as session:
        acc_result = await session.execute(select(func.count(TelegramAccount.id)).where(TelegramAccount.is_active == True))
        acc_count = acc_result.scalar() or 0

        active_result = await session.execute(select(func.count(DiscoveredGroup.id)).where(DiscoveredGroup.status == "active"))
        active_count = active_result.scalar() or 0

        completed_result = await session.execute(
            select(func.count(DiscoveredGroup.id)).where(DiscoveredGroup.status == "completed")
        )
        completed_count = completed_result.scalar() or 0

        total_spams_result = await session.execute(select(func.sum(DiscoveredGroup.spam_count)))
        total_spams = total_spams_result.scalar() or 0

    stats_msg = (
        "**THONG KE AUTO-MARKETING**\n\n"
        f"**So nick clone dang cay:** `{acc_count}` nick\n"
        f"**So nhom dang ep spam:** `{active_count}` nhom (tuan hoan 5 tieng/lan)\n"
        f"**So nhom da out (xong 20 lan):** `{completed_count}` nhom\n"
        f"**Tong luong tin nhan da rai:** `{total_spams}` tin\n\n"
        "*(Bot dang hoat dong hoan toan tu dong lap lich ngam phia sau.)*"
    )
    from teleflow.app.bot.keyboards.main_menu import main_menu_keyboard

    await callback.message.edit_text(stats_msg, reply_markup=main_menu_keyboard("vi"))
    await callback.answer()


@router.callback_query(F.data == "groups:list_active")
async def list_active_groups(callback: CallbackQuery) -> None:
    async with AsyncSessionFactory() as session:
        result = await session.execute(
            select(DiscoveredGroup)
            .where(DiscoveredGroup.status == "active")
            .order_by(DiscoveredGroup.created_at.desc())
            .limit(50)
        )
        groups = result.scalars().all()

    from teleflow.app.bot.keyboards.main_menu import main_menu_keyboard

    if not groups:
        await callback.message.edit_text(
            "Chua co nhom nao dang o trang thai cay spam.\n\n(Hay them tu khoa de bot di tim va join nhom.)",
            reply_markup=main_menu_keyboard("vi"),
        )
        await callback.answer()
        return

    lines = ["**Danh sach 50 nhom dang cay spam moi nhat:**\n"]
    for index, group in enumerate(groups, 1):
        title = group.title or "Nhom Private"

        safe_link = str(group.link)
        if not safe_link.startswith("http") and not safe_link.startswith("t.me"):
            safe_link = f"https://t.me/{safe_link}"
        elif safe_link.startswith("t.me"):
            safe_link = f"https://{safe_link}"

        lines.append(f"{index}. {title} - {safe_link} (Spam: {group.spam_count}/{group.max_spams})")

    text = "\n".join(lines)
    if len(text) > 4000:
        text = text[:4000] + "\n... (Con nua)"

    await callback.message.edit_text(text, reply_markup=main_menu_keyboard("vi"), disable_web_page_preview=True)
    await callback.answer()


@router.callback_query(F.data == "groups:test_spam")
async def force_test_spam(callback: CallbackQuery) -> None:
    await callback.message.edit_text(
        "Dang ep he thong ban spam lap tuc vao tat ca cac nhom active (bo qua bo dem 5 tieng). Vui long doi."
    )
    await callback.answer()

    from teleflow.app.bot.keyboards.main_menu import main_menu_keyboard
    from teleflow.app.services.auto_spam_service import run_auto_spam_cycle

    try:
        await run_auto_spam_cycle(force_ignore_timer=True)
        await callback.message.answer(
            "Da ban lenh spam hoan tat.\n"
            "Hay mo dien thoai dang dang nhap nick clone cua ban, hoac click cac duong link trong danh sach nhom de xem ket qua.",
            reply_markup=main_menu_keyboard("vi"),
        )
    except Exception as exc:
        await callback.message.answer(f"Co loi khi test: {exc}", reply_markup=main_menu_keyboard("vi"))
