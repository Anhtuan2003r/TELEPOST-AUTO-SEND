"""Background service for auto-discovering and joining channels."""

import asyncio
import logging
import random

from aiogram import Bot
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from telethon import TelegramClient
from telethon.errors import FloodWaitError, UserAlreadyParticipantError
from telethon.tl.functions.channels import JoinChannelRequest, LeaveChannelRequest
from telethon.tl.functions.contacts import SearchRequest
from telethon.tl.functions.messages import ImportChatInviteRequest

try:
    from googlesearch import search
except ImportError:
    search = None

from teleflow.app.config import get_settings
from teleflow.app.db.models.discovered_group import DiscoveredGroup
from teleflow.app.db.models.telegram_account import TelegramAccount
from teleflow.app.db.repositories.telegram_account import TelegramAccountRepository
from teleflow.app.db.session import AsyncSessionFactory
from teleflow.app.services.account_service import AccountService
from teleflow.app.telegram_clients.factory import TelegramClientFactory

logger = logging.getLogger(__name__)


class TargetDiscoveryService:
    """Discovers and joins telegram groups using active clones."""

    def __init__(self, session: AsyncSession, bot: Bot | None) -> None:
        self.session = session
        self.bot = bot
        self.settings = get_settings()
        self.accounts = TelegramAccountRepository(session)
        self.account_service = AccountService(session)

    async def _notify_admin(self, message: str) -> None:
        if self.bot is None or not self.settings.admin_ids:
            logger.info("Admin notification skipped: %s", message)
            return

        for admin_id in self.settings.admin_ids:
            try:
                await self.bot.send_message(chat_id=admin_id, text=message)
            except Exception as exc:
                logger.warning("Failed to notify admin %s: %s", admin_id, exc)

    def scrape_google_links(self, keyword: str, max_results: int = 15) -> list[str]:
        if search is None:
            logger.error("googlesearch-python not installed.")
            return []

        queries = [
            f'site:t.me/joinchat/ "{keyword}"',
            f'site:t.me/+ "{keyword}"',
            f'site:t.me/ "{keyword}"',
        ]

        found_links: set[str] = set()
        for query in queries:
            try:
                for url in search(query, num_results=max_results, sleep_interval=1, timeout=5):
                    if "t.me/" in url:
                        found_links.add(url)
            except Exception as exc:
                logger.error("Google scrape error: %s", exc)
                break

        return list(found_links)

    async def _is_processed(self, link: str, session: AsyncSession | None = None) -> bool:
        db_session = session or self.session
        result = await db_session.execute(select(DiscoveredGroup).where(DiscoveredGroup.link == link))
        return result.scalar_one_or_none() is not None

    async def _save_record(
        self,
        link: str,
        keyword: str,
        title: str,
        status: str,
        account_id: int | None = None,
        session: AsyncSession | None = None,
    ) -> None:
        db_session = session or self.session
        try:
            result = await db_session.execute(select(DiscoveredGroup).where(DiscoveredGroup.link == link))
            record = result.scalar_one_or_none()
            if record is None:
                record = DiscoveredGroup(
                    link=link,
                    keyword=keyword,
                    title=title,
                    status=status,
                    joined_by_account_id=account_id,
                )
                db_session.add(record)
            else:
                record.keyword = keyword
                record.title = title
                record.status = status
                if account_id is not None:
                    record.joined_by_account_id = account_id
            await db_session.commit()
        except Exception as exc:
            await db_session.rollback()
            logger.error("Cannot save record for %s: %s", link, exc)

    async def process_keywords(self, user_id: int, keywords: list[str]) -> None:
        active_accounts = await self.accounts.list_by_user(user_id)
        if not active_accounts:
            await self._notify_admin("That bai: khong co tai khoan clone nao. Hay them tai khoan truoc.")
            return

        await self._notify_admin(
            f"Bat dau quet va join nhom bang {len(active_accounts)} tai khoan clone. Dang xu ly {len(keywords)} tu khoa/link."
        )

        account = active_accounts[0]
        session_string = await self.account_service.get_decrypted_session(account)
        adapter = TelegramClientFactory.create(session_string, account.session_type)
        client: TelegramClient = adapter._client  # type: ignore[attr-defined]

        await client.connect()
        try:
            if not await client.is_user_authorized():
                await self._notify_admin(f"Tai khoan clone {account.display_name} da mat session.")
                return

            target_links: dict[str, str] = {}
            success_links: list[str] = []
            skipped_count = 0

            for keyword in keywords:
                keyword = keyword.strip()
                if not keyword:
                    continue

                if "t.me/" in keyword or "telegram.me/" in keyword or keyword.startswith("@"):
                    target_links[keyword] = keyword
                else:
                    await self._notify_admin(f"Dang cao link tu Google: {keyword} (gioi han 60s)")
                    try:
                        scraped = await asyncio.wait_for(
                            asyncio.to_thread(self.scrape_google_links, keyword),
                            timeout=60.0,
                        )
                        for link in scraped:
                            target_links[link] = keyword
                    except asyncio.TimeoutError:
                        await self._notify_admin("Google cham hoac tu choi. Chuyen sang tim bang API Telegram.")
                    except Exception:
                        pass

                    search_success, search_skipped = await self._search_and_join(client, keyword, account.id)
                    success_links.extend(search_success)
                    skipped_count += search_skipped

            if target_links:
                await self._notify_admin(
                    f"Bat dau join vao {len(target_links)} link. Random sleep 300-900s dang chay tren acc {account.display_name}."
                )
                for link, source_keyword in target_links.items():
                    result = await self._attempt_join_by_link(client, link, source_keyword, account.id)
                    if result == "SKIP":
                        skipped_count += 1
                    elif isinstance(result, str) and result.startswith("OK:"):
                        success_links.append(result)

            summary = "\n".join(success_links) if success_links else "Khong co nhom nao gia nhap them."
            report = (
                "Da ket thuc tien trinh tu tim va join nhom.\n\n"
                "Ket qua:\n"
                f"- Tong link tim duoc: {len(target_links)}\n"
                f"- Da bo qua: {skipped_count}\n"
                f"- Join thanh cong dot nay: {len(success_links)}\n\n"
                f"Danh sach moi join:\n{summary[:3000]}"
            )
            await self._notify_admin(report)
        finally:
            await client.disconnect()

    async def scrape_dexscreener_links(self, chain_filter: str) -> list[tuple[str, str]]:
        """Fetch latest token profiles from DexScreener and extract Telegram links for age-filtered coins."""
        url = "https://api.dexscreener.com/token-profiles/latest/v1"
        results: list[tuple[str, str]] = []
        try:
            import aiohttp
            import time

            async with aiohttp.ClientSession() as http_session:
                async with http_session.get(url, timeout=30) as response:
                    if response.status != 200:
                        return results
                    data = await response.json()
                    
                # Filter tokens matching the chain and having Telegram links
                candidate_profiles = []
                token_addresses = []
                for profile in data:
                    chain = profile.get("chainId", "").lower()
                    if chain_filter and chain_filter.lower() not in chain:
                        continue
                    
                    has_tg = any(link.get("type", "") == "telegram" and link.get("url") for link in profile.get("links", []))
                    if has_tg:
                        candidate_profiles.append(profile)
                        token_addresses.append(profile.get("tokenAddress"))

                # Now batch query pair info (max 30 addresses at a time is supported by batch API, data is usually max 30)
                # Keep it strictly under 30 to be safe
                token_addresses = token_addresses[:30]
                candidate_profiles = candidate_profiles[:30]
                
                if not token_addresses:
                    return results

                valid_tokens = set()
                now_ms = time.time() * 1000
                pairs_url = f"https://api.dexscreener.com/latest/dex/tokens/{','.join(token_addresses)}"
                
                async with http_session.get(pairs_url, timeout=30) as pairs_response:
                    if pairs_response.status == 200:
                        pairs_data = await pairs_response.json()
                        for pair in pairs_data.get("pairs", []):
                            base_token = pair.get("baseToken", {}).get("address")
                            if not base_token:
                                continue
                                
                            created_at = pair.get("pairCreatedAt", now_ms)
                            age_hours = (now_ms - created_at) / (1000 * 3600)
                            
                            if self.settings.min_coin_age_hours <= age_hours <= self.settings.max_coin_age_hours:
                                valid_tokens.add(base_token)
                
                # Yield tokens that passed the age filter
                for profile in candidate_profiles:
                    token_address = profile.get("tokenAddress")
                    if token_address in valid_tokens or not valid_tokens: 
                        # Allow if age passed, or API failed to fetch pairs
                        for link in profile.get("links", []):
                            if link.get("type") == "telegram" and link.get("url"):
                                results.append((link["url"], f"DexScreener[{profile.get('chainId', '').upper()}] {token_address}"))        
        except Exception as exc:
            logger.error("Error scraping DexScreener API: %s", exc)

        return results

    async def process_parallel_discovery(self, keyword: str, accounts: list[TelegramAccount]) -> None:
        """Fetch links and distribute them across clone accounts safely."""

        keyword = keyword.strip()
        if not keyword:
            return

        target_links: dict[str, str] = {}
        chain_filter = ""
        if "sol" in keyword.lower():
            chain_filter = "solana"
        elif "bsc" in keyword.lower() or "bnb" in keyword.lower():
            chain_filter = "bsc"

        logger.info("Bat dau quet DexScreener API cho mang: %s", chain_filter or "All Chains")
        for link, context in await self.scrape_dexscreener_links(chain_filter):
            target_links[link] = context

        logger.info("Dang tim nhom cong khai truc tiep tren Telegram cho tu khoa: %s", keyword)
        if accounts:
            search_account = accounts[0]
            session_string = await self.account_service.get_decrypted_session(search_account)
            adapter = TelegramClientFactory.create(session_string, search_account.session_type)
            search_client: TelegramClient = adapter._client  # type: ignore[attr-defined]

            await search_client.connect()
            try:
                if await search_client.is_user_authorized():
                    result = await search_client(SearchRequest(q=keyword, limit=30))
                    chats = getattr(result, "chats", [])
                    for chat in chats:
                        if getattr(chat, "megagroup", False) or getattr(chat, "broadcast", False):
                            identifier = getattr(chat, "username", None)
                            if identifier:
                                target_links[f"t.me/{identifier}"] = keyword
            except Exception as exc:
                logger.warning("Telegram API search failed for %s: %s", keyword, exc)
            finally:
                await search_client.disconnect()

        valid_links: list[tuple[str, str]] = []
        for link, source_keyword in target_links.items():
            if not await self._is_processed(str(link)):
                valid_links.append((link, source_keyword))

        if not valid_links:
            logger.info("Khong co link moi nao duoc cao ra trong chu ky nay.")
            return

        logger.info(
            "Bat dau chien dich phan bo %s link cho %s nick clone...",
            len(valid_links),
            len(accounts),
        )
        random.shuffle(valid_links)
        chunks = [valid_links[index:: len(accounts)] for index in range(len(accounts))]
        tasks = [
            self._worker_join_list(account, assigned_links)
            for account, assigned_links in zip(accounts, chunks)
            if assigned_links
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for result in results:
            if isinstance(result, Exception):
                logger.error("Worker error: %s", result)

    async def _worker_join_list(self, account: TelegramAccount, links: list[tuple[str, str]]) -> None:
        async with AsyncSessionFactory() as worker_session:
            worker_account = await worker_session.get(TelegramAccount, account.id)
            if worker_account is None:
                logger.warning("Bo qua worker cho account_id=%s vi khong tim thay account.", account.id)
                return

            account_service = AccountService(worker_session)
            session_string = await account_service.get_decrypted_session(worker_account)
            adapter = TelegramClientFactory.create(session_string, worker_account.session_type)
            client: TelegramClient = adapter._client  # type: ignore[attr-defined]

            await client.connect()
            try:
                if not await client.is_user_authorized():
                    logger.error("Clone %s mat session.", worker_account.display_name)
                    return

                for link, keyword in links:
                    logger.info("[%s] Dang check token %s | Link: %s", worker_account.display_name, keyword, link)

                    result: str | None = None
                    try:
                        result = await self._attempt_join_by_link(
                            client,
                            link,
                            keyword,
                            worker_account.id,
                            session=worker_session,
                        )
                    except Exception as exc:
                        logger.error("[%s] Loi bat ngo luc join: %s", worker_account.display_name, exc)
                        result = str(exc)

                    if isinstance(result, str) and result.startswith("OK:"):
                        delay = random.randint(600, 1200)
                        logger.info(
                            "[%s] JOIN THANH CONG: %s. Ngu %s giay (%.1f phut) cho luot tiep theo.",
                            worker_account.display_name,
                            result,
                            delay,
                            delay / 60,
                        )
                        await asyncio.sleep(delay)
                    else:
                        logger.info(
                            "[%s] BO QUA HOAC XIT: %s. Bat dau quet link ke tiep...",
                            worker_account.display_name,
                            result,
                        )
                        await asyncio.sleep(random.randint(10, 20))
            finally:
                await client.disconnect()

    async def _search_and_join(self, client: TelegramClient, keyword: str, account_id: int) -> tuple[list[str], int]:
        success: list[str] = []
        skipped = 0
        try:
            result = await client(SearchRequest(q=keyword, limit=15))
            chats = getattr(result, "chats", [])
            for chat in chats:
                if getattr(chat, "megagroup", False) or getattr(chat, "broadcast", False):
                    identifier = getattr(chat, "username", None) or getattr(chat, "id", None)
                    if identifier:
                        join_result = await self._attempt_join_by_link(
                            client,
                            identifier,
                            keyword,
                            account_id,
                            title=getattr(chat, "title", "Unknown"),
                        )
                        if join_result == "SKIP":
                            skipped += 1
                        elif isinstance(join_result, str) and join_result.startswith("OK:"):
                            success.append(join_result)
        except FloodWaitError as exc:
            await self._notify_admin(f"Bi gioi han tim kiem (FloodWait). Cho {exc.seconds} giay.")
            await asyncio.sleep(min(exc.seconds, 60))
        except Exception as exc:
            logger.error("Search error for %s: %s", keyword, exc)

        return success, skipped

    async def _attempt_join_by_link(
        self,
        client: TelegramClient,
        link: str | int,
        keyword: str,
        account_id: int,
        title: str = "",
        session: AsyncSession | None = None,
    ) -> str | None:
        target_name = title or str(link)
        link_str = str(link)

        if await self._is_processed(link_str, session=session):
            logger.info("Da xu ly link nay trong database, bo qua: %s", link_str)
            return "SKIP"

        try:
            if isinstance(link, str) and ("+" in link or "joinchat/" in link):
                invite_hash = link.split("+")[-1] if "+" in link else link.split("joinchat/")[-1]
                invite_hash = invite_hash.split("?")[0].strip("/")
                updates = await client(ImportChatInviteRequest(invite_hash))

                chat_title = target_name
                is_broadcast = False
                if hasattr(updates, "chats") and updates.chats:
                    chat_title = getattr(updates.chats[0], "title", target_name)
                    if getattr(updates.chats[0], "broadcast", False) and not getattr(updates.chats[0], "megagroup", False):
                        is_broadcast = True

                if is_broadcast:
                    try:
                        await client(LeaveChannelRequest(updates.chats[0]))
                    except Exception:
                        pass
                    await self._save_record(link_str, keyword, chat_title, "skipped_channel", account_id, session=session)
                    return "SKIP"

                await self._save_record(link_str, keyword, chat_title, "active", account_id, session=session)
                return f"OK: {chat_title} (Private)"

            username = link.split("t.me/")[-1].split("?")[0].strip("/") if isinstance(link, str) else link
            if isinstance(username, str) and (not username or username.startswith(("share", "c/", "s/"))):
                return None

            try:
                entity = await client.get_entity(username)
                if getattr(entity, "broadcast", False) and not getattr(entity, "megagroup", False):
                    await self._save_record(link_str, keyword, target_name, "skipped_channel", account_id, session=session)
                    return "SKIP"
            except Exception:
                pass

            updates = await client(JoinChannelRequest(username))
            chat_title = target_name
            if hasattr(updates, "chats") and updates.chats:
                chat_title = getattr(updates.chats[0], "title", target_name)

            await self._save_record(link_str, keyword, chat_title, "active", account_id, session=session)
            return f"OK: {chat_title} (@{username})"
        except UserAlreadyParticipantError:
            await self._save_record(link_str, keyword, target_name, "joined_previously", account_id, session=session)
            return "SKIP"
        except FloodWaitError as exc:
            await self._save_record(link_str, keyword, target_name, "failed_floodwait", account_id, session=session)
            await self._notify_admin(f"Spam limit. Can cho {exc.seconds} giay.")
            await asyncio.sleep(min(exc.seconds, 900))
            return None
        except Exception as exc:
            await self._save_record(link_str, keyword, target_name, "failed_or_restricted", account_id, session=session)
            error_message = str(exc).lower()
            if "banned" not in error_message and "invite" not in error_message:
                await self._notify_admin(f"Can kiem tra tay nhom: {target_name} ({link_str})\nLoi: {exc}")
            return None
