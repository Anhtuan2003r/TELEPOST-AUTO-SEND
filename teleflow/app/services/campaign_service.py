"""Campaign CRUD service."""

from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from teleflow.app.api.schemas.common import CampaignCreate
from teleflow.app.db.models.campaign import Campaign, ScheduleMode
from teleflow.app.db.models.campaign_target import CampaignTarget, ChatType
from teleflow.app.db.models.schedule import IntervalType, Schedule
from teleflow.app.db.repositories.campaign import CampaignRepository
from teleflow.app.scheduler.runner import get_scheduler_runner


class CampaignService:
    """Create and manage campaigns."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.campaigns = CampaignRepository(session)

    async def create_campaign(self, user_id: int, payload: CampaignCreate) -> Campaign:
        """Create a campaign with targets and schedule."""

        campaign = Campaign(
            user_id=user_id,
            telegram_account_id=payload.telegram_account_id,
            title=payload.title,
            description=payload.description,
            content_type=payload.content_type,
            message_text=payload.message_text,
            media_path=payload.media_path,
            media_file_id=payload.media_file_id,
            extra_payload_json=payload.extra_payload_json,
            schedule_mode=payload.schedule_mode,
            is_loop_enabled=payload.is_loop_enabled,
            min_delay_seconds=payload.min_delay_seconds,
            max_delay_seconds=payload.max_delay_seconds,
            retry_limit=payload.retry_limit,
            stop_on_fatal_error=payload.stop_on_fatal_error,
        )
        for target in payload.targets:
            campaign.targets.append(CampaignTarget(**target.model_dump()))
        if payload.schedule:
            campaign.schedule = Schedule(**payload.schedule.model_dump())
        await self.campaigns.save(campaign)
        await self.session.commit()
        return campaign

    async def list_campaigns(self, user_id: int) -> list[Campaign]:
        """List campaigns for a user."""

        return await self.campaigns.list_by_user(user_id)

    async def get_campaign(self, campaign_id: int) -> Campaign | None:
        """Load one campaign with relations."""

        return await self.campaigns.get(campaign_id)

    async def update_message_text(self, campaign_id: int, message_text: str) -> Campaign | None:
        """Update campaign message text."""

        campaign = await self.campaigns.get(campaign_id)
        if campaign is None:
            return None

        campaign.message_text = message_text
        await self.session.commit()
        return campaign

    async def update_title(self, campaign_id: int, title: str) -> Campaign | None:
        """Update campaign title."""

        campaign = await self.campaigns.get(campaign_id)
        if campaign is None:
            return None

        campaign.title = title
        await self.session.commit()
        return campaign

    async def update_media(
        self,
        campaign_id: int,
        *,
        content_type,
        media_path: str | None,
        media_file_id: str | None = None,
    ) -> Campaign | None:
        """Update media settings for a campaign."""

        campaign = await self.campaigns.get(campaign_id)
        if campaign is None:
            return None

        campaign.content_type = content_type
        campaign.media_path = media_path
        campaign.media_file_id = media_file_id
        await self.session.commit()
        return campaign

    async def add_target(
        self,
        campaign_id: int,
        *,
        chat_id: int,
        chat_title: str,
        chat_type: ChatType,
        topic_id: int | None = None,
        topic_title: str | None = None,
    ) -> Campaign | None:
        """Attach one target chat/topic to an existing campaign."""

        campaign = await self.campaigns.get(campaign_id)
        if campaign is None:
            return None

        exists = any(target.chat_id == chat_id and target.topic_id == topic_id for target in campaign.targets)
        if not exists:
            campaign.targets.append(
                CampaignTarget(
                    chat_id=chat_id,
                    chat_title=chat_title[:255],
                    chat_type=chat_type,
                    topic_id=topic_id,
                    topic_title=topic_title[:255] if topic_title else None,
                    position=len(campaign.targets),
                )
            )
            await self.session.commit()
        return campaign

    async def replace_targets(
        self,
        campaign_id: int,
        targets: list[dict],
    ) -> Campaign | None:
        """Replace all current targets with a new ordered set."""

        campaign = await self.campaigns.get(campaign_id)
        if campaign is None:
            return None

        campaign.targets.clear()
        for position, payload in enumerate(targets):
            campaign.targets.append(
                CampaignTarget(
                    chat_id=payload["chat_id"],
                    chat_title=payload["chat_title"][:255],
                    chat_type=payload["chat_type"],
                    topic_id=payload.get("topic_id"),
                    topic_title=(payload.get("topic_title") or "")[:255] or None,
                    position=position,
                )
            )
        await self.session.commit()
        return campaign

    async def set_once_schedule(
        self,
        campaign_id: int,
        run_at: datetime,
        timezone_name: str = "Asia/Ho_Chi_Minh",
    ) -> Campaign | None:
        """Set a one-time schedule for a campaign."""

        campaign = await self.campaigns.get(campaign_id)
        if campaign is None:
            return None

        campaign.schedule_mode = ScheduleMode.ONCE
        campaign.is_loop_enabled = False
        if campaign.schedule is None:
            campaign.schedule = Schedule(mode=ScheduleMode.ONCE.value, timezone=timezone_name, is_enabled=True)
        campaign.schedule.mode = ScheduleMode.ONCE.value
        campaign.schedule.timezone = timezone_name
        campaign.schedule.run_at = run_at
        campaign.schedule.interval_type = None
        campaign.schedule.interval_value = None
        campaign.schedule.next_run_at = run_at
        campaign.schedule.is_enabled = True
        await self.session.commit()
        get_scheduler_runner().schedule_campaign(campaign)
        return campaign

    async def set_recurring_schedule(
        self,
        campaign_id: int,
        interval_value: int,
        *,
        unit: str = "hours",
        timezone_name: str = "Asia/Ho_Chi_Minh",
    ) -> Campaign | None:
        """Set recurring schedule for a campaign in minutes or hours."""

        campaign = await self.campaigns.get(campaign_id)
        if campaign is None:
            return None

        if unit == "minutes":
            next_run = datetime.now(timezone.utc) + timedelta(minutes=interval_value)
            interval_type = IntervalType.CUSTOM
        else:
            next_run = datetime.now(timezone.utc) + timedelta(hours=interval_value)
            interval_type = IntervalType.HOURLY
        campaign.schedule_mode = ScheduleMode.RECURRING
        campaign.is_loop_enabled = False
        if campaign.schedule is None:
            campaign.schedule = Schedule(mode=ScheduleMode.RECURRING.value, timezone=timezone_name, is_enabled=True)
        campaign.schedule.mode = ScheduleMode.RECURRING.value
        campaign.schedule.timezone = timezone_name
        campaign.schedule.run_at = None
        campaign.schedule.interval_type = interval_type
        campaign.schedule.interval_value = interval_value
        campaign.schedule.next_run_at = next_run
        campaign.schedule.is_enabled = True
        await self.session.commit()
        get_scheduler_runner().schedule_campaign(campaign)
        return campaign

    async def set_hourly_schedule(
        self,
        campaign_id: int,
        interval_hours: int,
        timezone_name: str = "Asia/Ho_Chi_Minh",
    ) -> Campaign | None:
        """Backward-compatible hourly recurring schedule setter."""

        return await self.set_recurring_schedule(
            campaign_id,
            interval_hours,
            unit="hours",
            timezone_name=timezone_name,
        )

    async def set_loop_schedule(
        self,
        campaign_id: int,
        *,
        min_delay_seconds: int,
        max_delay_seconds: int,
        timezone_name: str = "Asia/Ho_Chi_Minh",
    ) -> Campaign | None:
        """Enable loop mode for a campaign."""

        campaign = await self.campaigns.get(campaign_id)
        if campaign is None:
            return None

        campaign.schedule_mode = ScheduleMode.LOOP
        campaign.is_loop_enabled = True
        campaign.min_delay_seconds = min_delay_seconds
        campaign.max_delay_seconds = max_delay_seconds
        if campaign.schedule is None:
            campaign.schedule = Schedule(mode=ScheduleMode.LOOP.value, timezone=timezone_name, is_enabled=True)
        campaign.schedule.mode = ScheduleMode.LOOP.value
        campaign.schedule.timezone = timezone_name
        campaign.schedule.run_at = None
        campaign.schedule.interval_type = None
        campaign.schedule.interval_value = None
        campaign.schedule.next_run_at = datetime.now(timezone.utc) + timedelta(seconds=min_delay_seconds)
        campaign.schedule.is_enabled = True
        await self.session.commit()
        get_scheduler_runner().schedule_campaign(campaign)
        return campaign

    async def disable_schedule(self, campaign_id: int) -> Campaign | None:
        """Disable scheduling for a campaign."""

        campaign = await self.campaigns.get(campaign_id)
        if campaign is None:
            return None

        campaign.is_loop_enabled = False
        if campaign.schedule is not None:
            campaign.schedule.is_enabled = False
            campaign.schedule.next_run_at = None
        await self.session.commit()
        get_scheduler_runner().remove_job(f"campaign:{campaign_id}")
        return campaign

    async def delete_campaign(self, campaign_id: int) -> bool:
        """Delete one campaign and all dependent records."""

        campaign = await self.campaigns.get(campaign_id)
        if campaign is None:
            return False

        await self.session.delete(campaign)
        await self.session.commit()
        get_scheduler_runner().remove_job(f"campaign:{campaign_id}")
        return True
