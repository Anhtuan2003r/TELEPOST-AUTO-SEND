"""Seed default plans into the configured database."""

import asyncio

from teleflow.app.db.repositories.plan import PlanRepository
from teleflow.app.db.session import AsyncSessionFactory, init_db


async def main() -> None:
    await init_db()
    async with AsyncSessionFactory() as session:
        repo = PlanRepository(session)
        await repo.seed_defaults()
        await session.commit()


if __name__ == "__main__":
    asyncio.run(main())
