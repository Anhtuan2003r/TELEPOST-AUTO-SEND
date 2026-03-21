"""Billing placeholder service."""

from sqlalchemy.ext.asyncio import AsyncSession

from teleflow.app.db.repositories.plan import PlanRepository


class BillingService:
    """Plan listing and billing placeholder logic."""

    def __init__(self, session: AsyncSession) -> None:
        self.plans = PlanRepository(session)

    async def list_plans(self):
        return await self.plans.list_all()

