"""Automated cycling service to repeatedly spam discovered groups and auto-leave."""

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from telethon.tl.functions.channels import LeaveChannelRequest

from teleflow.app.config import get_settings
from teleflow.app.db.models.discovered_group import DiscoveredGroup
from teleflow.app.db.session import AsyncSessionFactory
from teleflow.app.services.account_service import AccountService
from teleflow.app.telegram_clients.factory import TelegramClientFactory

logger = logging.getLogger(__name__)


async def run_auto_spam_cycle(force_ignore_timer: bool = False) -> None:
    """Scheduled job to scan for due groups and send spam messages or leave."""

    logger.info("Bat dau tien trinh kiem tra Auto-Spam Cycle (Force=%s)...", force_ignore_timer)
    settings = get_settings()
    spam_message = settings.spam_message

    async with AsyncSessionFactory() as session:
        now = datetime.utcnow()
        five_hours_ago = now - timedelta(hours=5)

        result = await session.execute(
            select(DiscoveredGroup)
            .where(DiscoveredGroup.status == "active")
            .where(DiscoveredGroup.spam_count <= DiscoveredGroup.max_spams)
            .where(DiscoveredGroup.joined_by_account_id.isnot(None))
        )
        groups = result.scalars().all()
        if not groups:
            return

        account_service = AccountService(session)
        for group in groups:
            if not force_ignore_timer and group.last_spammed_at and group.last_spammed_at > five_hours_ago:
                continue

            logger.info("Nem spam vao nhom: %s", group.title or group.link)
            try:
                await session.refresh(group, ["account"])
                if not group.account:
                    continue

                session_string = await account_service.get_decrypted_session(group.account)
                adapter = TelegramClientFactory.create(session_string, group.account.session_type)
                client = adapter._client  # type: ignore[attr-defined]

                await client.connect()
                try:
                    if not await client.is_user_authorized():
                        continue

                    target_identifier = str(group.link)
                    if "joinchat/" in target_identifier or "+" in target_identifier:
                        try:
                            entity = None
                            async for dialog in client.iter_dialogs():
                                if dialog.title == group.title:
                                    entity = dialog.entity
                                    break
                            if not entity:
                                logger.warning("Could not find private group in dialogs: %s", group.title)
                                continue
                        except Exception as exc:
                            logger.error("Error finding private group %s: %s", group.title, exc)
                            continue
                    else:
                        clean_link = target_identifier.split("t.me/")[-1].split("?")[0].strip("/")
                        entity = await client.get_entity(clean_link)

                    if group.spam_count + 1 >= group.max_spams:
                        await client(LeaveChannelRequest(entity))
                        group.status = "completed"
                        group.spam_count += 1
                        logger.info("Da out nhom thanh cong %s sau %d lan spam.", group.link, group.spam_count)
                    else:
                        await client.send_message(entity, spam_message)
                        group.spam_count += 1
                        group.last_spammed_at = now
                        logger.info("Da rai spam thanh cong vao %s (lan thu %d)", group.link, group.spam_count)

                    await session.commit()
                    await asyncio.sleep(5)
                except Exception as exc:
                    error_message = str(exc).lower()
                    logger.error("Loi khi spam/out nhom %s: %s", group.link, exc)

                    if "can't write" in error_message or "restricted" in error_message or "forbidden" in error_message:
                        try:
                            if "entity" in locals() and entity:
                                await client(LeaveChannelRequest(entity))
                        except Exception:
                            pass

                        group.status = "restricted"
                        await session.commit()
                        logger.warning("Nhom %s khoa chat. Da tu dong roi nhom va danh dau 'restricted'.", group.link)
                finally:
                    await client.disconnect()
            except Exception as exc:
                logger.error("Loi khi chuan bi account cho nhom %s: %s", group.link, exc)
