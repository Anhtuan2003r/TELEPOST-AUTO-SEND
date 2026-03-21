"""Scheduler job functions."""

from sqlalchemy.ext.asyncio import AsyncSession

from teleflow.app.db.repositories.campaign import CampaignRepository
from teleflow.app.db.repositories.telegram_account import TelegramAccountRepository
from teleflow.app.db.session import AsyncSessionFactory
from teleflow.app.services.account_service import AccountService
from teleflow.app.services.execution_service import ExecutionService


async def execute_campaign_job(session: AsyncSession, campaign_id: int) -> None:
    """Load campaign and trigger execution."""

    campaigns = CampaignRepository(session)
    campaign = await campaigns.get(campaign_id)
    if not campaign:
        return
    accounts = TelegramAccountRepository(session)
    account = await accounts.get(campaign.telegram_account_id)
    if not account:
        return
    account_service = AccountService(session)
    decrypted_session = await account_service.get_decrypted_session(account)
    execution = ExecutionService(session)
    await execution.run_campaign(campaign, decrypted_session)


async def execute_campaign_job_by_id(campaign_id: int) -> None:
    """Create a DB session and execute one scheduled campaign."""

    async with AsyncSessionFactory() as session:
        await execute_campaign_job(session, campaign_id)

