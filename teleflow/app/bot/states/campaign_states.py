"""Campaign state machine."""

from aiogram.fsm.state import State, StatesGroup


class CampaignCreateStates(StatesGroup):
    waiting_for_account = State()
    waiting_for_title = State()
    waiting_for_content_type = State()
    waiting_for_text = State()
    waiting_for_edit_title = State()
    waiting_for_edit_text = State()
    waiting_for_edit_media = State()
    waiting_for_media = State()
    waiting_for_targets = State()
    waiting_for_topics = State()
    waiting_for_schedule = State()
    waiting_for_schedule_once = State()
    waiting_for_schedule_hours = State()
    waiting_for_schedule_loop = State()
    waiting_for_confirmation = State()
