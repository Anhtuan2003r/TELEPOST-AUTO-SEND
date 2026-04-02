"""APScheduler runtime integration."""

from __future__ import annotations

from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from teleflow.app.config import get_settings
from teleflow.app.db.models.campaign import Campaign, ScheduleMode
from teleflow.app.db.models.schedule import IntervalType, Schedule
from teleflow.app.db.session import AsyncSessionFactory
from teleflow.app.scheduler.jobs import execute_campaign_job_by_id
from teleflow.app.scheduler.registry import JobRegistry
from teleflow.app.services.auto_spam_service import run_auto_spam_cycle
from teleflow.app.services.auto_discovery_service import run_auto_discovery_cycle


class SchedulerRunner:
    """Owns scheduler lifecycle and campaign job registration."""

    def __init__(self) -> None:
        settings = get_settings()
        self._scheduler = AsyncIOScheduler(timezone=settings.default_timezone)
        self.registry = JobRegistry()

    async def start(self) -> None:
        if not self._scheduler.running:
            self._scheduler.start()
            self.add_interval_job("auto_spam_cycle", run_auto_spam_cycle, 300)
            self.add_interval_job("auto_discovery_cycle", run_auto_discovery_cycle, 300)

    async def stop(self) -> None:
        if self._scheduler.running:
            self._scheduler.shutdown(wait=False)

    def add_interval_job(self, job_id: str, func, seconds: int, *args) -> None:
        self._scheduler.add_job(
            func,
            "interval",
            id=job_id,
            seconds=max(1, seconds),
            args=args,
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        self.registry.set(job_id, job_id)

    def add_date_job(self, job_id: str, func, run_at: datetime, *args) -> None:
        self._scheduler.add_job(
            func,
            "date",
            id=job_id,
            run_date=run_at,
            args=args,
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        self.registry.set(job_id, job_id)

    def remove_job(self, job_id: str) -> None:
        if self._scheduler.get_job(job_id) is not None:
            self._scheduler.remove_job(job_id)
        self.registry.remove(job_id)

    def _job_id(self, campaign_id: int) -> str:
        return f"campaign:{campaign_id}"

    def schedule_campaign(self, campaign: Campaign) -> None:
        """Register or update a job for one campaign."""

        job_id = self._job_id(campaign.id)
        self.remove_job(job_id)

        schedule = campaign.schedule
        if schedule is None or not schedule.is_enabled:
            return

        if campaign.schedule_mode == ScheduleMode.ONCE and schedule.run_at:
            self.add_date_job(job_id, execute_campaign_job_by_id, schedule.run_at, campaign.id)
            return

        if campaign.schedule_mode == ScheduleMode.RECURRING:
            interval_seconds = 3600
            if schedule.interval_type == IntervalType.CUSTOM:
                interval_seconds = max(60, (schedule.interval_value or 5) * 60)
            elif schedule.interval_type == IntervalType.HOURLY:
                interval_seconds = max(3600, (schedule.interval_value or 1) * 3600)
            elif schedule.interval_type == IntervalType.DAILY:
                interval_seconds = max(86400, (schedule.interval_value or 1) * 86400)
            elif schedule.interval_type == IntervalType.WEEKLY:
                interval_seconds = max(604800, (schedule.interval_value or 1) * 604800)
            self.add_interval_job(job_id, execute_campaign_job_by_id, interval_seconds, campaign.id)
            return

        if campaign.schedule_mode == ScheduleMode.LOOP:
            interval_seconds = max(1, campaign.min_delay_seconds)
            self.add_interval_job(job_id, execute_campaign_job_by_id, interval_seconds, campaign.id)

    async def sync_enabled_campaigns(self) -> None:
        """Load all enabled schedules from DB and register jobs."""

        async with AsyncSessionFactory() as session:
            result = await session.execute(
                select(Campaign)
                .join(Campaign.schedule)
                .where(Schedule.is_enabled.is_(True))
                .options(
                    selectinload(Campaign.schedule),
                    selectinload(Campaign.telegram_account),
                    selectinload(Campaign.targets),
                )
            )
            campaigns = list(result.scalars().all())

        for campaign in campaigns:
            self.schedule_campaign(campaign)


_scheduler_runner: SchedulerRunner | None = None


def get_scheduler_runner() -> SchedulerRunner:
    """Return a process-wide scheduler runner."""

    global _scheduler_runner
    if _scheduler_runner is None:
        _scheduler_runner = SchedulerRunner()
    return _scheduler_runner
