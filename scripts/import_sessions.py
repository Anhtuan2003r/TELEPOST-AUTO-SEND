import asyncio
import sys
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import selectinload
from telethon import TelegramClient
from telethon.sessions import StringSession

# Add project root to sys.path
script_dir = Path(__file__).parent.resolve()
project_root = script_dir.parent
sys.path.append(str(project_root))

from teleflow.app.config import get_settings
from teleflow.app.core.security import SessionCipher
from teleflow.app.db.models.plan import Plan
from teleflow.app.db.models.telegram_account import SessionType, TelegramAccount
from teleflow.app.db.models.user import User
from teleflow.app.db.repositories.telegram_account import TelegramAccountRepository

# Add volume_share to path so we can import bot_config
volume_share_path = project_root.parent / "volume_share"
sys.path.append(str(volume_share_path))
try:
    import bot_config
except ImportError:
    print("Failed to import bot_config. Make sure volume_share is located at:", volume_share_path)
    sys.exit(1)


def _resolve_max_accounts(user: User, fallback_plan: Plan | None) -> int | None:
    plan = user.active_plan or fallback_plan
    return plan.max_accounts if plan is not None else None


async def main():
    settings = get_settings()
    engine = create_async_engine(settings.database_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    cipher = SessionCipher()

    async with async_session() as session:
        admin_user_id = settings.admin_bot_user_ids[0] if settings.admin_bot_user_ids else None
        if not admin_user_id:
            print("ERROR: No ADMIN_BOT_USER_IDS found in settings.")
            return

        plan_result = await session.execute(select(Plan).where(Plan.code == "free"))
        fallback_plan = plan_result.scalar_one_or_none()

        result = await session.execute(
            select(User)
            .options(selectinload(User.active_plan))
            .where(User.telegram_bot_user_id == admin_user_id)
        )
        user = result.scalar_one_or_none()

        if not user:
            print(f"Creating default admin user for Telegram ID {admin_user_id}...")
            user = User(
                telegram_bot_user_id=admin_user_id,
                username="admin",
                full_name="admin",
                active_plan_id=fallback_plan.id if fallback_plan else None,
                is_admin=True,
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)

        user_id = user.id
        repo = TelegramAccountRepository(session)
        existing = await repo.list_by_user(user_id)
        existing_phones = [account.phone for account in existing if account.phone]
        max_accounts = _resolve_max_accounts(user, fallback_plan)

        if max_accounts is not None and len(existing_phones) >= max_accounts:
            print(f"Skipping import: user already reached plan limit ({len(existing_phones)}/{max_accounts} accounts).")
            return

        for acc in bot_config.ACCOUNTS:
            if max_accounts is not None and len(existing_phones) >= max_accounts:
                print(f"Reached plan limit ({len(existing_phones)}/{max_accounts} accounts). Stopping import.")
                break

            name = acc.get("name")
            api_id = acc.get("api_id")
            api_hash = acc.get("api_hash")
            if not api_id or not api_hash or not name:
                continue

            session_file_path = volume_share_path / "sessions" / f"{name}.session"
            if not session_file_path.exists():
                print(f"Skipping {name}: No SQLite session file found at {session_file_path}")
                continue

            print(f"Attempting to migrate session for: {name}")
            client = TelegramClient(str(volume_share_path / "sessions" / name), int(api_id), api_hash)

            try:
                await client.connect()
                if not await client.is_user_authorized():
                    print(f"{name}: User is not authorized/logged in.")
                    await client.disconnect()
                    continue

                me = await client.get_me()
                if me.phone in existing_phones:
                    print(f"{name}: Account already in database (Skipping).")
                    await client.disconnect()
                    continue

                string_session = StringSession.save(client.session)
                encrypted_session = cipher.encrypt(string_session)
                display_name = " ".join(part for part in [me.first_name, me.last_name] if part) or str(me.id)
                account_label = f"{name} ({display_name})"

                account = TelegramAccount(
                    user_id=user_id,
                    account_label=account_label,
                    telegram_user_id=me.id,
                    username=me.username,
                    display_name=display_name,
                    phone=me.phone,
                    encrypted_session_string=encrypted_session,
                    session_type=SessionType.TELETHON,
                    is_active=True,
                    last_validated_at=datetime.now(timezone.utc),
                )
                session.add(account)
                await session.commit()
                existing_phones.append(me.phone)
                print(f"Successfully migrated: {name} ({me.phone})")
            except Exception as exc:
                print(f"Error migrating {name}: {exc}")
            finally:
                await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
