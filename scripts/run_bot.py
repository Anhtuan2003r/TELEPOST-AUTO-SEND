"""Run the TeleFlow Telegram bot via long polling only."""

import asyncio
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from teleflow.app.bot.runner import BotRunner
from teleflow.app.core.logging import configure_logging
from teleflow.app.db.session import init_db
from teleflow.app.scheduler.runner import get_scheduler_runner


async def main() -> None:
    configure_logging("INFO")
    await init_db()

    scheduler = get_scheduler_runner()
    await scheduler.start()
    await scheduler.sync_enabled_campaigns()

    runner = BotRunner()
    await runner.start()
    try:
        while True:
            await asyncio.sleep(3600)
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    finally:
        await runner.stop()
        await scheduler.stop()


if __name__ == "__main__":
    asyncio.run(main())
