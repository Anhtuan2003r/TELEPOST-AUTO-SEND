"""Campaign keyboards."""

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from teleflow.app.core.i18n import translate


def campaign_actions_keyboard(locale: str = "vi") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=translate("menu.back", locale), callback_data="menu:main")
    builder.button(text=translate("menu.cancel", locale), callback_data="menu:main")
    builder.adjust(2)
    return builder.as_markup()


def campaign_saved_keyboard(
    campaign_id: int,
    locale: str = "vi",
    *,
    is_running: bool = False,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text="⏳ Dừng chiến dịch" if is_running else "▶ Chạy ngay",
        callback_data=f"campaign:stop:{campaign_id}" if is_running else f"campaign:run:{campaign_id}",
    )
    builder.button(
        text="⏰ Cài lịch",
        callback_data=f"campaign:schedule:{campaign_id}",
    )
    builder.button(
        text="✏ Sửa tên",
        callback_data=f"campaign:edittitle:{campaign_id}",
    )
    builder.button(
        text="📝 Sửa nội dung",
        callback_data=f"campaign:editcontent:{campaign_id}",
    )
    builder.button(
        text="🖼 Sửa media",
        callback_data=f"campaign:editmedia:{campaign_id}",
    )
    builder.button(
        text="🎯 Sửa nơi gửi",
        callback_data=f"campaign:targets:{campaign_id}",
    )
    builder.button(
        text="📋 Tất cả chiến dịch",
        callback_data="campaign:list",
    )
    builder.button(
        text="🗑 Xóa chiến dịch",
        callback_data=f"campaign:deleteconfirm:{campaign_id}",
    )
    builder.button(text="🏠 Về menu chính", callback_data="menu:main")
    builder.adjust(2, 2, 2, 1, 1)
    return builder.as_markup()


def campaign_delete_confirm_keyboard(campaign_id: int, locale: str = "vi") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="Xóa luôn", callback_data=f"campaign:delete:{campaign_id}")
    builder.button(text=translate("menu.back", locale), callback_data=f"campaign:detail:{campaign_id}")
    builder.adjust(1)
    return builder.as_markup()


def campaign_list_keyboard(campaigns: list[dict], locale: str = "vi") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for campaign in campaigns:
        builder.button(
            text=f"#{campaign['id']} {campaign['title'][:24]}",
            callback_data=f"campaign:detail:{campaign['id']}",
        )
    builder.button(text="Tạo chiến dịch mới", callback_data="campaign:create")
    builder.button(text=translate("menu.back", locale), callback_data="menu:main")
    builder.adjust(1)
    return builder.as_markup()


def campaign_target_picker_keyboard(
    *,
    campaign_id: int,
    dialogs: list[dict],
    page: int,
    selected_indexes: set[int] | None = None,
    selected_topics: dict[str, list[int]] | None = None,
    locale: str = "vi",
    page_size: int = 5,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    start = page * page_size
    end = start + page_size
    selected_indexes = selected_indexes or set()
    selected_topics = selected_topics or {}

    for index, dialog in enumerate(dialogs[start:end], start=start):
        title = (dialog.get("title") or str(dialog.get("id")))[:24]
        prefix = "✅" if index in selected_indexes else "⬜"
        suffix = ""
        topic_count = len(selected_topics.get(str(index), []))
        if dialog.get("is_forum"):
            suffix = " (có topic)"
            if topic_count:
                suffix += f" · {topic_count} topic"
        builder.button(
            text=f"{prefix} {title}{suffix}",
            callback_data=f"campaign:targettoggle:{campaign_id}:{index}",
        )
        if dialog.get("is_forum"):
            builder.button(
                text=translate("campaign.create.topics_button", locale),
                callback_data=f"campaign:topics:{campaign_id}:{index}",
            )

    if page > 0:
        builder.button(
            text=translate("campaign.create.prev_page", locale),
            callback_data=f"campaign:targetpage:{campaign_id}:{page - 1}",
        )
    if end < len(dialogs):
        builder.button(
            text=translate("campaign.create.next_page", locale),
            callback_data=f"campaign:targetpage:{campaign_id}:{page + 1}",
        )
    builder.button(
        text="Xong bước 3: Lưu target",
        callback_data=f"campaign:targetdone:{campaign_id}",
    )
    builder.button(
        text="Quay lại campaign",
        callback_data=f"campaign:detail:{campaign_id}",
    )
    builder.adjust(1, 2, 1, 2, 1, 2, 1)
    return builder.as_markup()


def campaign_topic_picker_keyboard(
    *,
    campaign_id: int,
    chat_index: int,
    topics: list[dict],
    selected_topic_indexes: set[int] | None = None,
    locale: str = "vi",
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    selected_topic_indexes = selected_topic_indexes or set()
    for index, topic in enumerate(topics):
        prefix = "✅" if index in selected_topic_indexes else "⬜"
        title = (topic.get("title") or str(topic.get("id")))[:28]
        if not topic.get("is_selectable", True):
            title = f"🔒 {title}"
        builder.button(
            text=f"{prefix} {title}",
            callback_data=f"campaign:topictoggle:{campaign_id}:{chat_index}:{index}",
        )
    builder.button(
        text=translate("campaign.create.done_topics", locale),
        callback_data=f"campaign:topicsdone:{campaign_id}:{chat_index}",
    )
    builder.button(
        text=translate("campaign.create.back_to_chats", locale),
        callback_data=f"campaign:targets:{campaign_id}",
    )
    builder.adjust(1)
    return builder.as_markup()


def campaign_schedule_keyboard(
    campaign_id: int,
    locale: str = "vi",
    section: str = "main",
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    if section == "main":
        builder.button(
            text=translate("campaign.schedule.once_button", locale),
            callback_data=f"campaign:schedulemenu:{campaign_id}:once",
        )
        builder.button(
            text=translate("campaign.schedule.hourly_button", locale),
            callback_data=f"campaign:schedulemenu:{campaign_id}:hourly",
        )
        builder.button(
            text=translate("campaign.schedule.loop_button", locale),
            callback_data=f"campaign:schedulemenu:{campaign_id}:loop",
        )
        builder.button(
            text=translate("campaign.schedule.disable_button", locale),
            callback_data=f"campaign:schedulemode:{campaign_id}:disable",
        )
        builder.button(
            text="Hoàn tất",
            callback_data=f"campaign:detail:{campaign_id}",
        )
        builder.adjust(1)
        return builder.as_markup()

    if section == "once":
        builder.button(text="15 phút nữa", callback_data=f"campaign:schedulepreset:{campaign_id}:once:15m")
        builder.button(text="1 giờ nữa", callback_data=f"campaign:schedulepreset:{campaign_id}:once:1h")
        builder.button(text="Tối nay 20:00", callback_data=f"campaign:schedulepreset:{campaign_id}:once:today20")
        builder.button(text="Sáng mai 08:00", callback_data=f"campaign:schedulepreset:{campaign_id}:once:tomorrow8")
        builder.button(
            text="Tự nhập thời gian",
            callback_data=f"campaign:schedulemode:{campaign_id}:once",
        )
        builder.button(text=translate("menu.back", locale), callback_data=f"campaign:schedule:{campaign_id}")
        builder.adjust(2, 2, 1, 1)
        return builder.as_markup()

    if section == "hourly":
        builder.button(text="Moi 15 phut", callback_data=f"campaign:schedulepreset:{campaign_id}:hourly:15m")
        builder.button(text="Moi 30 phut", callback_data=f"campaign:schedulepreset:{campaign_id}:hourly:30m")
        builder.button(text="Moi 1 gio", callback_data=f"campaign:schedulepreset:{campaign_id}:hourly:1h")
        builder.button(text="Moi 3 gio", callback_data=f"campaign:schedulepreset:{campaign_id}:hourly:3h")
        builder.button(
            text="Tu nhap phut/gio",
            callback_data=f"campaign:schedulemode:{campaign_id}:hourly",
        )
        builder.button(text=translate("menu.back", locale), callback_data=f"campaign:schedule:{campaign_id}")
        builder.adjust(2, 2, 1, 1)
        return builder.as_markup()

    if section == "loop":
        builder.button(text="An toàn 8-25s", callback_data=f"campaign:schedulepreset:{campaign_id}:loop:8-25")
        builder.button(text="Nhanh 5-12s", callback_data=f"campaign:schedulepreset:{campaign_id}:loop:5-12")
        builder.button(text="Chậm 30-90s", callback_data=f"campaign:schedulepreset:{campaign_id}:loop:30-90")
        builder.button(text="Rất chậm 60-180s", callback_data=f"campaign:schedulepreset:{campaign_id}:loop:60-180")
        builder.button(
            text="Tự nhập khoảng loop",
            callback_data=f"campaign:schedulemode:{campaign_id}:loop",
        )
        builder.button(text=translate("menu.back", locale), callback_data=f"campaign:schedule:{campaign_id}")
        builder.adjust(2, 2, 1, 1)
        return builder.as_markup()

    return builder.as_markup()

