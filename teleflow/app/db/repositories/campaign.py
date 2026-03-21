"""Campaign repository."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from teleflow.app.db.models.campaign import Campaign


class CampaignRepository:
    """Persistence helpers for campaigns."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, campaign_id: int) -> Campaign | None:
        result = await self.session.execute(
            select(Campaign)
            .where(Campaign.id == campaign_id)
            .options(
                selectinload(Campaign.targets),
                selectinload(Campaign.schedule),
                selectinload(Campaign.telegram_account),
            )
        )
        return result.scalar_one_or_none()

    async def list_by_user(self, user_id: int) -> list[Campaign]:
        result = await self.session.execute(
            select(Campaign).where(Campaign.user_id == user_id).order_by(Campaign.created_at.desc())
        )
        return list(result.scalars().all())

    async def save(self, campaign: Campaign) -> Campaign:
        self.session.add(campaign)
        await self.session.flush()
        return campaign

