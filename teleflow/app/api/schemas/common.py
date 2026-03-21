"""Shared API and service DTOs."""

from datetime import datetime

from pydantic import BaseModel, Field

from teleflow.app.db.models.campaign import CampaignContentType, CampaignStatus, ScheduleMode
from teleflow.app.db.models.campaign_target import ChatType
from teleflow.app.db.models.schedule import IntervalType
from teleflow.app.db.models.telegram_account import SessionType


class AccountConnectRequest(BaseModel):
    account_label: str = Field(min_length=1, max_length=255)
    session_string: str = Field(min_length=1)
    session_type: SessionType = SessionType.TELETHON


class TelegramAccountRead(BaseModel):
    id: int
    account_label: str
    telegram_user_id: int
    username: str | None
    display_name: str
    phone: str | None
    is_active: bool


class CampaignTargetCreate(BaseModel):
    chat_id: int
    chat_title: str
    chat_type: ChatType
    topic_id: int | None = None
    topic_title: str | None = None
    position: int = 0


class ScheduleCreate(BaseModel):
    mode: ScheduleMode
    run_at: datetime | None = None
    interval_type: IntervalType | None = None
    interval_value: int | None = None
    weekdays_json: str | None = None
    timezone: str = "Asia/Ho_Chi_Minh"
    is_enabled: bool = True


class CampaignCreate(BaseModel):
    telegram_account_id: int
    title: str
    description: str | None = None
    content_type: CampaignContentType = CampaignContentType.TEXT
    message_text: str | None = None
    media_path: str | None = None
    media_file_id: str | None = None
    extra_payload_json: str | None = None
    schedule_mode: ScheduleMode = ScheduleMode.ONCE
    is_loop_enabled: bool = False
    min_delay_seconds: int = 1
    max_delay_seconds: int = 3
    retry_limit: int = 1
    stop_on_fatal_error: bool = False
    targets: list[CampaignTargetCreate] = Field(default_factory=list)
    schedule: ScheduleCreate | None = None


class CampaignRead(BaseModel):
    id: int
    title: str
    content_type: CampaignContentType
    status: CampaignStatus
    schedule_mode: ScheduleMode

