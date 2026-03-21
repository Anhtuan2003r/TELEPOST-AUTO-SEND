"""Campaign worker entrypoint."""

from sqlalchemy.ext.asyncio import AsyncSession

from teleflow.app.scheduler.jobs import execute_campaign_job


async def run_campaign_worker(session: AsyncSession, campaign_id: int) -> None:
    """Proxy worker for scheduler-driven execution."""

    await execute_campaign_job(session, campaign_id)

