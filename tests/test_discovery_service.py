import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from teleflow.app.db import models  # noqa: F401
from teleflow.app.db.base import Base
from teleflow.app.db.models.discovered_group import DiscoveredGroup
from teleflow.app.services.target_discovery_service import TargetDiscoveryService


@pytest.mark.asyncio
async def test_notify_admin_without_bot_does_not_raise():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as session:
        service = TargetDiscoveryService(session, None)
        await service._notify_admin("background message")


@pytest.mark.asyncio
async def test_save_record_updates_existing_row():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as session:
        service = TargetDiscoveryService(session, None)
        await service._save_record("t.me/example", "alpha", "Group A", "active", 1)
        await service._save_record("t.me/example", "beta", "Group B", "restricted", 2)

        result = await session.execute(select(DiscoveredGroup))
        rows = list(result.scalars().all())
        assert len(rows) == 1
        assert rows[0].keyword == "beta"
        assert rows[0].title == "Group B"
        assert rows[0].status == "restricted"
        assert rows[0].joined_by_account_id == 2
