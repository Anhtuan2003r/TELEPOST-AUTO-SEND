"""Plan repository and seeds."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from teleflow.app.db.models.plan import Plan


PLAN_SEEDS = [
    {
        "code": "free",
        "name": "Free",
        "price": Decimal("0.00"),
        "currency": "USD",
        "max_accounts": 1,
        "max_groups": 3,
        "allow_loop": False,
        "allow_rich_media": False,
        "allow_multi_account": False,
        "allow_reports": False,
        "allow_proxy": False,
    },
    {
        "code": "basic",
        "name": "Basic",
        "price": Decimal("9.99"),
        "currency": "USD",
        "max_accounts": 2,
        "max_groups": 10,
        "allow_loop": True,
        "allow_rich_media": True,
        "allow_multi_account": False,
        "allow_reports": True,
        "allow_proxy": False,
    },
    {
        "code": "pro",
        "name": "Pro",
        "price": Decimal("29.99"),
        "currency": "USD",
        "max_accounts": 10,
        "max_groups": 100,
        "allow_loop": True,
        "allow_rich_media": True,
        "allow_multi_account": True,
        "allow_reports": True,
        "allow_proxy": True,
    },
    {
        "code": "enterprise",
        "name": "Enterprise",
        "price": Decimal("99.99"),
        "currency": "USD",
        "max_accounts": 999,
        "max_groups": 9999,
        "allow_loop": True,
        "allow_rich_media": True,
        "allow_multi_account": True,
        "allow_reports": True,
        "allow_proxy": True,
    },
]


class PlanRepository:
    """Plan persistence helpers."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_code(self, code: str) -> Plan | None:
        result = await self.session.execute(select(Plan).where(Plan.code == code))
        return result.scalar_one_or_none()

    async def list_all(self) -> list[Plan]:
        result = await self.session.execute(select(Plan).order_by(Plan.id.asc()))
        return list(result.scalars().all())

    async def seed_defaults(self) -> None:
        for payload in PLAN_SEEDS:
            if await self.get_by_code(payload["code"]):
                continue
            self.session.add(Plan(**payload))
        await self.session.flush()

