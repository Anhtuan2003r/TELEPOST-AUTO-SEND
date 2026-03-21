"""Telegram account management service."""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
import logging
import re

from sqlalchemy.ext.asyncio import AsyncSession
from telethon import TelegramClient
from telethon.errors import (
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    PhoneNumberInvalidError,
    SessionPasswordNeededError,
)
from telethon.sessions import StringSession
from telethon.tl.custom.qrlogin import QRLogin

from teleflow.app.api.schemas.common import AccountConnectRequest
from teleflow.app.config import get_settings
from teleflow.app.core.exceptions import AuthorizationError, PlanLimitError
from teleflow.app.core.security import SessionCipher
from teleflow.app.db.models.telegram_account import SessionType, TelegramAccount
from teleflow.app.db.repositories.plan import PlanRepository
from teleflow.app.db.repositories.telegram_account import TelegramAccountRepository
from teleflow.app.db.repositories.user import UserRepository
from teleflow.app.telegram_clients.factory import TelegramClientFactory


@dataclass
class PendingPhoneLogin:
    """In-memory context for a Telegram phone login flow."""

    client: TelegramClient
    api_id: int
    api_hash: str
    phone: str
    phone_code_hash: str
    created_at: datetime


@dataclass
class PendingQrLogin:
    """In-memory context for a Telegram QR login flow."""

    client: TelegramClient
    api_id: int
    api_hash: str
    qr_login: QRLogin
    created_at: datetime
    wait_task: asyncio.Task


_PENDING_LOGINS: dict[int, PendingPhoneLogin] = {}
_PENDING_QR_LOGINS: dict[int, PendingQrLogin] = {}
logger = logging.getLogger(__name__)


class AccountService:
    """Connect, validate, store, and manage Telegram accounts."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.accounts = TelegramAccountRepository(session)
        self.plans = PlanRepository(session)
        self.users = UserRepository(session)
        self.cipher = SessionCipher()

    async def start_phone_login(
        self,
        user_id: int,
        phone: str,
        api_id: int | None = None,
        api_hash: str | None = None,
        force_resend: bool = False,
    ) -> None:
        """Send Telegram login code to the provided phone number."""

        await self._ensure_plan_capacity(user_id)

        normalized_phone = self._normalize_phone(phone)
        settings = get_settings()
        resolved_api_id = api_id if api_id is not None else settings.telegram_api_id
        resolved_api_hash = api_hash.strip() if api_hash is not None else settings.telegram_api_hash
        if resolved_api_id <= 0 or not resolved_api_hash or resolved_api_hash == "your_telegram_api_hash":
            raise AuthorizationError("Telegram API credentials are not configured.")

        existing_pending = _PENDING_LOGINS.get(user_id)
        if (
            not force_resend
            and existing_pending is not None
            and existing_pending.phone == normalized_phone
            and existing_pending.api_id == resolved_api_id
            and existing_pending.api_hash == resolved_api_hash
            and (datetime.now(timezone.utc) - existing_pending.created_at).total_seconds() < 120
        ):
            logger.info(
                "Reusing active OTP session for user_id=%s phone=%s age_seconds=%s",
                user_id,
                normalized_phone,
                int((datetime.now(timezone.utc) - existing_pending.created_at).total_seconds()),
            )
            return

        await self.cancel_pending_login(user_id)
        client = TelegramClient(
            StringSession(),
            resolved_api_id,
            resolved_api_hash,
        )
        await client.connect()
        try:
            sent_code = await client.send_code_request(normalized_phone)
            logger.info(
                "Telegram OTP sent user_id=%s phone=%s api_id=%s timeout=%s type=%s",
                user_id,
                normalized_phone,
                resolved_api_id,
                getattr(sent_code, "timeout", None),
                sent_code.type.__class__.__name__ if getattr(sent_code, "type", None) is not None else None,
            )
        except PhoneNumberInvalidError as exc:
            await client.disconnect()
            raise AuthorizationError("Phone number is invalid.") from exc

        _PENDING_LOGINS[user_id] = PendingPhoneLogin(
            client=client,
            api_id=resolved_api_id,
            api_hash=resolved_api_hash,
            phone=normalized_phone,
            phone_code_hash=sent_code.phone_code_hash,
            created_at=datetime.now(timezone.utc),
        )

    async def verify_phone_code(self, user_id: int, code: str) -> TelegramAccount | str:
        """Verify OTP code. Returns 'password_required' if 2FA is enabled."""

        pending = self._get_pending_login(user_id)
        logger.info(
            "Verifying Telegram OTP user_id=%s phone=%s code_age_seconds=%s",
            user_id,
            pending.phone,
            int((datetime.now(timezone.utc) - pending.created_at).total_seconds()),
        )
        try:
            await pending.client.sign_in(
                phone=pending.phone,
                code=self._normalize_code(code),
                phone_code_hash=pending.phone_code_hash,
            )
            logger.info(
                "Telegram OTP accepted user_id=%s phone=%s",
                user_id,
                pending.phone,
            )
        except SessionPasswordNeededError:
            logger.info("Telegram login requires 2FA password for user_id=%s", user_id)
            return "password_required"
        except PhoneCodeInvalidError as exc:
            logger.warning(
                "Telegram OTP invalid for user_id=%s phone=%s code_age_seconds=%s",
                user_id,
                pending.phone,
                int((datetime.now(timezone.utc) - pending.created_at).total_seconds()),
            )
            raise AuthorizationError("Phone code is invalid.") from exc
        except PhoneCodeExpiredError as exc:
            logger.warning(
                "Telegram OTP expired for user_id=%s phone=%s code_age_seconds=%s",
                user_id,
                pending.phone,
                int((datetime.now(timezone.utc) - pending.created_at).total_seconds()),
            )
            await self.cancel_pending_login(user_id)
            raise AuthorizationError("Phone code expired.") from exc

        return await self._persist_pending_login(user_id)

    async def verify_password(self, user_id: int, password: str) -> TelegramAccount:
        """Complete Telegram sign-in using the account password."""

        pending_client = self._get_pending_client_for_password(user_id)
        try:
            await pending_client.sign_in(password=password)
        except PasswordHashInvalidError as exc:
            raise AuthorizationError("Password is invalid.") from exc

        return await self._persist_authorized_client(user_id)

    async def start_qr_login(
        self,
        user_id: int,
        api_id: int | None = None,
        api_hash: str | None = None,
        force_new: bool = False,
    ) -> tuple[str, datetime]:
        """Start Telegram QR login and return the QR URL and expiry."""

        await self._ensure_plan_capacity(user_id)

        settings = get_settings()
        resolved_api_id = api_id if api_id is not None else settings.telegram_api_id
        resolved_api_hash = api_hash.strip() if api_hash is not None else settings.telegram_api_hash
        if resolved_api_id <= 0 or not resolved_api_hash or resolved_api_hash == "your_telegram_api_hash":
            raise AuthorizationError("Telegram API credentials are not configured.")

        existing_pending = _PENDING_QR_LOGINS.get(user_id)
        if (
            not force_new
            and existing_pending is not None
            and existing_pending.api_id == resolved_api_id
            and existing_pending.api_hash == resolved_api_hash
            and not existing_pending.wait_task.done()
        ):
            return existing_pending.qr_login.url, existing_pending.qr_login.expires

        await self.cancel_pending_qr_login(user_id)
        client = TelegramClient(StringSession(), resolved_api_id, resolved_api_hash)
        await client.connect()
        qr_login = await client.qr_login()
        wait_task = asyncio.create_task(qr_login.wait())
        _PENDING_QR_LOGINS[user_id] = PendingQrLogin(
            client=client,
            api_id=resolved_api_id,
            api_hash=resolved_api_hash,
            qr_login=qr_login,
            created_at=datetime.now(timezone.utc),
            wait_task=wait_task,
        )
        logger.info(
            "Telegram QR login created user_id=%s api_id=%s expires_at=%s",
            user_id,
            resolved_api_id,
            qr_login.expires.isoformat(),
        )
        return qr_login.url, qr_login.expires

    async def check_qr_login_status(self, user_id: int) -> TelegramAccount | str:
        """Check whether a QR login has completed."""

        pending = _PENDING_QR_LOGINS.get(user_id)
        if pending is None:
            raise AuthorizationError("No pending QR login session found.")
        if not pending.wait_task.done():
            return "pending"

        try:
            await pending.wait_task
        except SessionPasswordNeededError:
            logger.info("Telegram QR login requires 2FA password for user_id=%s", user_id)
            return "password_required"
        except asyncio.TimeoutError as exc:
            logger.warning("Telegram QR login expired for user_id=%s", user_id)
            await self.cancel_pending_qr_login(user_id)
            raise AuthorizationError("QR login expired.") from exc
        except Exception as exc:
            logger.exception("Telegram QR login failed for user_id=%s", user_id)
            await self.cancel_pending_qr_login(user_id)
            raise AuthorizationError("QR login failed.") from exc

        return await self._persist_authorized_client(user_id)

    async def connect_account(self, user_id: int, payload: AccountConnectRequest) -> TelegramAccount:
        """Validate a session and persist the encrypted account."""

        await self._ensure_plan_capacity(user_id)

        client = TelegramClientFactory.create(payload.session_string, payload.session_type)
        try:
            if not await client.validate_session():
                raise AuthorizationError("Session validation failed.")
            me = await client.get_me()
        finally:
            await client.disconnect()

        existing_accounts = await self.accounts.list_by_user(user_id)
        account = TelegramAccount(
            user_id=user_id,
            account_label=payload.account_label,
            telegram_user_id=me["telegram_user_id"],
            username=me.get("username"),
            display_name=me["display_name"],
            phone=me.get("phone"),
            encrypted_session_string=self.cipher.encrypt(payload.session_string),
            session_type=payload.session_type,
            is_active=not existing_accounts,
            last_validated_at=datetime.now(timezone.utc),
        )
        await self.accounts.save(account)
        await self.session.commit()
        return account

    async def list_accounts(self, user_id: int) -> list[TelegramAccount]:
        """Return connected accounts."""

        return await self.accounts.list_by_user(user_id)

    async def get_decrypted_session(self, account: TelegramAccount) -> str:
        """Decrypt a stored session string."""

        return self.cipher.decrypt(account.encrypted_session_string)

    async def cancel_pending_login(self, user_id: int) -> None:
        """Cancel and close an in-progress Telegram login."""

        pending = _PENDING_LOGINS.pop(user_id, None)
        if pending is not None:
            await pending.client.disconnect()

    async def cancel_pending_qr_login(self, user_id: int) -> None:
        """Cancel and close an in-progress Telegram QR login."""

        pending = _PENDING_QR_LOGINS.pop(user_id, None)
        if pending is not None:
            pending.wait_task.cancel()
            try:
                await pending.wait_task
            except BaseException:
                pass
            await pending.client.disconnect()

    async def _ensure_plan_capacity(self, user_id: int) -> None:
        existing_accounts = await self.accounts.list_by_user(user_id)
        user = await self.users.get(user_id)
        plan = user.active_plan if user else await self.plans.get_by_code("free")
        if plan and len(existing_accounts) >= plan.max_accounts:
            raise PlanLimitError("Current plan does not allow more connected accounts.")

    def _get_pending_login(self, user_id: int) -> PendingPhoneLogin:
        pending = _PENDING_LOGINS.get(user_id)
        if pending is None:
            raise AuthorizationError("No pending login session found.")
        return pending

    def _get_pending_client_for_password(self, user_id: int) -> TelegramClient:
        phone_pending = _PENDING_LOGINS.get(user_id)
        if phone_pending is not None:
            return phone_pending.client
        qr_pending = _PENDING_QR_LOGINS.get(user_id)
        if qr_pending is not None:
            return qr_pending.client
        raise AuthorizationError("No pending login session found.")

    async def _persist_pending_login(self, user_id: int) -> TelegramAccount:
        pending = self._get_pending_login(user_id)
        return await self._persist_client_session(user_id, pending.client)

    async def _persist_authorized_client(self, user_id: int) -> TelegramAccount:
        phone_pending = _PENDING_LOGINS.get(user_id)
        if phone_pending is not None:
            return await self._persist_client_session(user_id, phone_pending.client)
        qr_pending = _PENDING_QR_LOGINS.get(user_id)
        if qr_pending is not None:
            return await self._persist_client_session(user_id, qr_pending.client)
        raise AuthorizationError("No pending login session found.")

    async def _persist_client_session(self, user_id: int, client: TelegramClient) -> TelegramAccount:
        try:
            if not await client.is_user_authorized():
                raise AuthorizationError("Telegram sign-in did not complete.")

            me = await client.get_me()
            if me is None:
                raise AuthorizationError("Unable to load Telegram account profile.")

            existing_accounts = await self.accounts.list_by_user(user_id)
            display_name = " ".join(part for part in [me.first_name, me.last_name] if part) or str(me.id)
            account = TelegramAccount(
                user_id=user_id,
                account_label=self._build_account_label(display_name, me.username, me.phone),
                telegram_user_id=me.id,
                username=me.username,
                display_name=display_name,
                phone=me.phone,
                encrypted_session_string=self.cipher.encrypt(client.session.save()),
                session_type=SessionType.TELETHON,
                is_active=not existing_accounts,
                last_validated_at=datetime.now(timezone.utc),
            )
            await self.accounts.save(account)
            await self.session.commit()
            return account
        finally:
            await self.cancel_pending_login(user_id)
            await self.cancel_pending_qr_login(user_id)

    @staticmethod
    def _normalize_phone(phone: str) -> str:
        normalized = re.sub(r"[^\d+]", "", phone.strip())
        if not normalized:
            raise AuthorizationError("Phone number is invalid.")
        if not normalized.startswith("+"):
            normalized = f"+{normalized}"
        return normalized

    @staticmethod
    def _normalize_code(code: str) -> str:
        normalized = re.sub(r"\s+", "", code.strip())
        if not normalized:
            raise AuthorizationError("Phone code is invalid.")
        return normalized

    @staticmethod
    def _build_account_label(display_name: str, username: str | None, phone: str | None) -> str:
        if display_name:
            return display_name
        if username:
            return f"@{username}"
        return phone or "Telegram account"
