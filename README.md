# TeleFlow

TeleFlow is a production-structured Python scaffold for a Telegram campaign automation platform using a userbot architecture. It uses a Telegram bot UI for orchestration and Telethon as the primary Telegram user client adapter.

## Stack

- Python 3.11+
- FastAPI
- Aiogram 3
- Telethon
- SQLAlchemy 2.0
- APScheduler
- SQLite locally, PostgreSQL-ready structure
- Pydantic Settings

## Current scope

This scaffold includes:

- typed app config and bootstrap
- SQLAlchemy models for all requested core entities
- repository and service layers
- session-string encryption via Fernet
- Telethon adapter abstraction and Pyrogram scaffold
- bot menu/handler/keyboards skeleton
- campaign execution engine and scheduler shell
- i18n files for `vi` and `en`
- plan seeding script
- basic test coverage

The project is intentionally scaffold-first. Telegram integration and bot conversation flows are wired structurally, but several production details still need full implementation, especially persistent scheduler recovery, richer FSM flows, admin tools, and full integration testing.

## Structure

```text
teleflow/
  app/
    api/
    bot/
    core/
    db/
    locales/
    scheduler/
    services/
    telegram_clients/
    workers/
```

## Local setup

1. Create a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Copy `.env.example` to `.env` and set:
   `BOT_TOKEN`, `ADMIN_BOT_USER_IDS`, `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`, and a valid Fernet key for `SESSION_ENCRYPTION_KEY`.

4. Seed plans:

```bash
python scripts/seed_plans.py
```

5. Run the API app:

```bash
uvicorn teleflow.app.main:app --reload
```

6. Or run only the Telegram bot polling process:

```bash
python scripts/run_bot.py
```

## Notes

- Import root is `teleflow.app...`, so run commands from the repository root.
- `SESSION_ENCRYPTION_KEY` must be a valid base64 Fernet key.
- `ADMIN_BOT_USER_IDS` accepts a comma-separated list of Telegram bot user IDs allowed to open the admin panel and send broadcasts.
- `scripts/run_bot.py` is the simplest way to run the bot-only admin panel and menu flow.
- APScheduler is integrated as the v1 scheduler runtime shell; persistent job store configuration is the next production step.

## Tests

```bash
pytest
```
