"""Campaign scheduling service."""

from datetime import timedelta

from teleflow.app.core.time import utc_now
from teleflow.app.db.models.campaign import Campaign, ScheduleMode
from teleflow.app.db.models.schedule import IntervalType


class ScheduleService:
    """Calculate scheduler metadata for campaign jobs."""

    def compute_next_run(self, campaign: Campaign) -> object | None:
        """Calculate the next run timestamp for a campaign."""

        schedule = campaign.schedule
        if not schedule or not schedule.is_enabled:
            return None
        if campaign.schedule_mode == ScheduleMode.ONCE:
            return schedule.run_at
        if campaign.schedule_mode == ScheduleMode.LOOP:
            return utc_now() + timedelta(seconds=campaign.min_delay_seconds)
        if schedule.interval_type == IntervalType.HOURLY:
            return utc_now() + timedelta(hours=schedule.interval_value or 1)
        if schedule.interval_type == IntervalType.DAILY:
            return utc_now() + timedelta(days=schedule.interval_value or 1)
        if schedule.interval_type == IntervalType.WEEKLY:
            return utc_now() + timedelta(weeks=schedule.interval_value or 1)
        return utc_now() + timedelta(minutes=schedule.interval_value or 5)

