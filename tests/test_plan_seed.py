import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from teleflow.app.db.base import Base
from teleflow.app.db.repositories.plan import PlanRepository
from teleflow.app.db import models  # noqa: F401


@pytest.mark.asyncio
async def test_plan_seed_defaults():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as session:
        repo = PlanRepository(session)
        await repo.seed_defaults()
        await session.commit()

        plans = await repo.list_all()
        assert len(plans) == 4
        assert {plan.code for plan in plans} == {"free", "basic", "pro", "enterprise"}
