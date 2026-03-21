"""Account connection handlers."""

from datetime import datetime
from io import BytesIO

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, Message
import qrcode

from teleflow.app.bot.keyboards.auth import auth_intro_keyboard, otp_actions_keyboard, qr_actions_keyboard
from teleflow.app.bot.keyboards.main_menu import build_main_menu_keyboard
from teleflow.app.bot.states.auth_states import AuthStates
from teleflow.app.api.schemas.common import AccountConnectRequest
from teleflow.app.config import get_settings
from teleflow.app.core.exceptions import AuthorizationError, PlanLimitError
from teleflow.app.core.i18n import translate
from teleflow.app.db.session import AsyncSessionFactory
from teleflow.app.services.account_service import AccountService
from teleflow.app.services.auth_service import AuthService

router = Router()


async def _get_or_create_current_user(message: Message | CallbackQuery):
    actor = message.from_user
    locale = get_settings().default_language
    async with AsyncSessionFactory() as session:
        auth_service = AuthService(session)
        return await auth_service.get_or_create_user(
            telegram_bot_user_id=actor.id,
            username=actor.username,
            full_name=actor.full_name,
            language_code=locale,
        )


async def _show_loading(message: Message, text: str) -> Message:
    return await message.answer(text)


async def _clear_loading(loading_message: Message | None) -> None:
    if loading_message is None:
        return
    try:
        await loading_message.delete()
    except Exception:
        pass


async def _delete_message_safe(message: Message | None) -> None:
    if message is None:
        return
    try:
        await message.delete()
    except Exception:
        pass


async def _delete_user_input_safe(message: Message) -> None:
    try:
        await message.delete()
    except Exception:
        pass


async def _render_wizard_prompt(
    *,
    state: FSMContext,
    source: Message | CallbackQuery,
    text: str,
    reply_markup=None,
) -> Message:
    """Render or replace the wizard prompt message."""

    state_data = await state.get_data()
    prompt_message_id = state_data.get("wizard_prompt_message_id")

    if isinstance(source, CallbackQuery):
        if prompt_message_id:
            try:
                await source.bot.edit_message_text(
                    chat_id=source.message.chat.id,
                    message_id=prompt_message_id,
                    text=text,
                    reply_markup=reply_markup,
                )
                await state.update_data(wizard_prompt_message_id=prompt_message_id)
                return source.message
            except Exception:
                pass

        if getattr(source.message, "text", None):
            prompt_message = source.message
            await prompt_message.edit_text(text, reply_markup=reply_markup)
            await state.update_data(wizard_prompt_message_id=prompt_message.message_id)
            return prompt_message

        prompt_message = await source.message.answer(text, reply_markup=reply_markup)
        await state.update_data(wizard_prompt_message_id=prompt_message.message_id)
        return prompt_message

    prompt_message: Message | None = None
    if prompt_message_id:
        try:
            await source.bot.edit_message_text(
                chat_id=source.chat.id,
                message_id=prompt_message_id,
                text=text,
                reply_markup=reply_markup,
            )
            await state.update_data(wizard_prompt_message_id=prompt_message_id)
            return source
        except Exception:
            prompt_message = None

    if prompt_message is None:
        old_prompt_id = state_data.get("wizard_prompt_message_id")
        if old_prompt_id:
            try:
                await source.bot.delete_message(chat_id=source.chat.id, message_id=old_prompt_id)
            except Exception:
                pass
        prompt_message = await source.answer(text, reply_markup=reply_markup)
        await state.update_data(wizard_prompt_message_id=prompt_message.message_id)

    return prompt_message


async def _show_ephemeral_result(message: Message, text: str, reply_markup=None) -> None:
    await message.answer(text, reply_markup=reply_markup)


def _build_qr_image_bytes(url: str) -> bytes:
    qr_image = qrcode.make(url)
    buffer = BytesIO()
    qr_image.save(buffer, format="PNG")
    return buffer.getvalue()


async def _delete_stored_qr_message(message: Message, state: FSMContext) -> None:
    state_data = await state.get_data()
    qr_message_id = state_data.get("qr_message_id")
    if not qr_message_id:
        return
    try:
        await message.bot.delete_message(chat_id=message.chat.id, message_id=qr_message_id)
    except Exception:
        pass


async def _send_qr_login_prompt(
    *,
    message: Message,
    state: FSMContext,
    locale: str,
    qr_url: str,
    expires_at: datetime,
) -> None:
    await _delete_stored_qr_message(message, state)
    qr_bytes = _build_qr_image_bytes(qr_url)
    qr_message = await message.answer_photo(
        photo=BufferedInputFile(qr_bytes, filename="teleflow-login-qr.png"),
        caption=translate(
            "auth.qr_ready",
            locale=locale,
            expires_at=expires_at.strftime("%H:%M:%S UTC"),
        ),
        reply_markup=qr_actions_keyboard(qr_url, locale),
    )
    await state.update_data(qr_message_id=qr_message.message_id)


async def _send_code_for_current_state(
    message: Message,
    state: FSMContext,
    locale: str,
    *,
    force_resend: bool = False,
    actor_source: Message | CallbackQuery | None = None,
) -> bool:
    """Send or resend OTP using values stored in FSM state."""

    state_data = await state.get_data()
    api_id = state_data.get("api_id")
    api_hash = state_data.get("api_hash")
    phone = state_data.get("phone")
    if not phone:
        await _render_wizard_prompt(
            state=state,
            source=message,
            text=translate("auth.phone_invalid", locale=locale),
        )
        return False

    loading_message = await _show_loading(message, translate("auth.loading_send_code", locale=locale))
    try:
        user = await _get_or_create_current_user(actor_source or message)
        async with AsyncSessionFactory() as session:
            account_service = AccountService(session)
            try:
                await account_service.start_phone_login(
                    user.id,
                    phone,
                    api_id=api_id,
                    api_hash=api_hash,
                    force_resend=force_resend,
                )
            except PlanLimitError:
                await state.clear()
                await _show_ephemeral_result(message, translate("auth.plan_limit", locale=locale))
                return False
            except AuthorizationError as exc:
                error_text = str(exc).lower()
                await _render_wizard_prompt(
                    state=state,
                    source=message,
                    text=(
                        translate("auth.telegram_api_missing", locale=locale)
                        if "api credentials" in error_text
                        else translate("auth.phone_invalid", locale=locale)
                    ),
                    reply_markup=otp_actions_keyboard(locale),
                )
                return False
    finally:
        await _clear_loading(loading_message)

    await state.set_state(AuthStates.waiting_for_code)
    await _render_wizard_prompt(
        state=state,
        source=message,
        text=translate("auth.code_sent", locale=locale),
        reply_markup=otp_actions_keyboard(locale),
    )
    return True


@router.callback_query(F.data == "auth:connect")
async def start_connect_flow(callback: CallbackQuery, state: FSMContext) -> None:
    """Show API setup help before phone-based login."""

    locale = get_settings().default_language
    user = await _get_or_create_current_user(callback)
    async with AsyncSessionFactory() as session:
        account_service = AccountService(session)
        await account_service.cancel_pending_login(user.id)
        await account_service.cancel_pending_qr_login(user.id)
    await state.clear()
    await _render_wizard_prompt(
        state=state,
        source=callback,
        text=translate("auth.api_intro", locale=locale),
        reply_markup=auth_intro_keyboard(locale),
    )
    await callback.answer()


@router.callback_query(F.data == "auth:have_api")
async def continue_after_api_ready(callback: CallbackQuery, state: FSMContext) -> None:
    """Ask the user for API ID before phone input."""

    locale = get_settings().default_language
    await state.set_state(AuthStates.waiting_for_api_id)
    await _render_wizard_prompt(
        state=state,
        source=callback,
        text=translate("auth.enter_api_id", locale=locale),
    )
    await state.update_data(login_method="phone")
    await callback.answer()


@router.callback_query(F.data == "auth:qr")
async def continue_with_qr_login(callback: CallbackQuery, state: FSMContext) -> None:
    """Ask for API ID before generating a Telegram QR login."""

    locale = get_settings().default_language
    await state.set_state(AuthStates.waiting_for_api_id)
    await state.update_data(login_method="qr")
    await _render_wizard_prompt(
        state=state,
        source=callback,
        text=translate("auth.enter_api_id", locale=locale),
    )
    await callback.answer()


@router.callback_query(F.data == "auth:session")
async def start_session_string_flow(callback: CallbackQuery, state: FSMContext) -> None:
    """Fallback login using an existing Telethon string session."""

    locale = get_settings().default_language
    await state.set_state(AuthStates.waiting_for_session_string)
    await _render_wizard_prompt(
        state=state,
        source=callback,
        text=translate("auth.enter_session_string", locale=locale),
    )
    await callback.answer()


@router.callback_query(F.data == "auth:resend_code")
async def resend_login_code(callback: CallbackQuery, state: FSMContext) -> None:
    """Resend OTP without forcing the user to re-enter API values."""

    locale = get_settings().default_language
    await _send_code_for_current_state(
        callback.message,
        state,
        locale,
        force_resend=True,
        actor_source=callback,
    )
    await callback.answer()


@router.message(AuthStates.waiting_for_api_id)
async def receive_api_id(message: Message, state: FSMContext) -> None:
    """Collect Telegram API ID."""

    locale = get_settings().default_language
    raw_api_id = (message.text or "").strip()
    await _delete_user_input_safe(message)
    if not raw_api_id.isdigit():
        await _render_wizard_prompt(
            state=state,
            source=message,
            text=translate("auth.api_id_invalid", locale=locale),
        )
        return

    await state.update_data(api_id=int(raw_api_id))
    await state.set_state(AuthStates.waiting_for_api_hash)
    await _render_wizard_prompt(
        state=state,
        source=message,
        text=translate("auth.enter_api_hash", locale=locale),
    )


@router.message(AuthStates.waiting_for_api_hash)
async def receive_api_hash(message: Message, state: FSMContext) -> None:
    """Collect Telegram API HASH and continue to phone input."""

    locale = get_settings().default_language
    api_hash = (message.text or "").strip()
    await _delete_user_input_safe(message)
    if len(api_hash) < 8:
        await _render_wizard_prompt(
            state=state,
            source=message,
            text=translate("auth.api_hash_invalid", locale=locale),
        )
        return

    await state.update_data(api_hash=api_hash)
    state_data = await state.get_data()
    if state_data.get("login_method") == "qr":
        loading_message = await _show_loading(message, translate("auth.loading_prepare_qr", locale=locale))
        try:
            user = await _get_or_create_current_user(message)
            async with AsyncSessionFactory() as session:
                account_service = AccountService(session)
                qr_url, expires_at = await account_service.start_qr_login(
                    user.id,
                    api_id=state_data.get("api_id"),
                    api_hash=api_hash,
                )
        except AuthorizationError:
            await _render_wizard_prompt(
                state=state,
                source=message,
                text=translate("auth.telegram_api_missing", locale=locale),
            )
            return
        finally:
            await _clear_loading(loading_message)

        await state.set_state(AuthStates.waiting_for_qr_status)
        await _render_wizard_prompt(
            state=state,
            source=message,
            text=translate("auth.qr_intro", locale=locale),
        )
        await _send_qr_login_prompt(
            message=message,
            state=state,
            locale=locale,
            qr_url=qr_url,
            expires_at=expires_at,
        )
        return

    await state.set_state(AuthStates.waiting_for_phone)
    await _render_wizard_prompt(
        state=state,
        source=message,
        text=translate("auth.enter_phone", locale=locale),
    )


@router.message(AuthStates.waiting_for_phone)
async def receive_phone_number(message: Message, state: FSMContext) -> None:
    """Start Telegram login by phone number."""

    locale = get_settings().default_language
    phone = (message.text or "").strip()
    await _delete_user_input_safe(message)
    await state.update_data(phone=phone)
    await _send_code_for_current_state(message, state, locale)


@router.callback_query(F.data == "auth:qr_check")
async def check_qr_login(callback: CallbackQuery, state: FSMContext) -> None:
    """Check whether the QR login has completed."""

    locale = get_settings().default_language
    user = await _get_or_create_current_user(callback)
    async with AsyncSessionFactory() as session:
        account_service = AccountService(session)
        try:
            result = await account_service.check_qr_login_status(user.id)
        except AuthorizationError as exc:
            await callback.answer(str(exc), show_alert=True)
            return

    if result == "pending":
        await callback.answer(translate("auth.qr_pending", locale=locale), show_alert=True)
        return

    if result == "password_required":
        await state.set_state(AuthStates.waiting_for_password)
        await _render_wizard_prompt(
            state=state,
            source=callback.message,
            text=translate("auth.password_required", locale=locale),
        )
        await callback.answer()
        return

    state_data = await state.get_data()
    qr_message_id = state_data.get("qr_message_id")
    await state.clear()
    prompt_id = state_data.get("wizard_prompt_message_id")
    if prompt_id:
        try:
            await callback.message.bot.delete_message(chat_id=callback.message.chat.id, message_id=prompt_id)
        except Exception:
            pass
    if qr_message_id:
        try:
            await callback.message.bot.delete_message(chat_id=callback.message.chat.id, message_id=qr_message_id)
        except Exception:
            pass
    is_admin = callback.from_user.id in get_settings().admin_ids
    await _show_ephemeral_result(
        callback.message,
        translate("auth.connect_success", locale=locale, display_name=result.display_name),
        reply_markup=build_main_menu_keyboard(locale, include_admin=is_admin),
    )
    await callback.answer()


@router.callback_query(F.data == "auth:qr_refresh")
async def refresh_qr_login(callback: CallbackQuery, state: FSMContext) -> None:
    """Generate a fresh QR login token."""

    locale = get_settings().default_language
    state_data = await state.get_data()
    api_id = state_data.get("api_id")
    api_hash = state_data.get("api_hash")
    if not api_id or not api_hash:
        await callback.answer(translate("auth.qr_missing_context", locale=locale), show_alert=True)
        return

    loading_message = await _show_loading(callback.message, translate("auth.loading_prepare_qr", locale=locale))
    try:
        user = await _get_or_create_current_user(callback)
        async with AsyncSessionFactory() as session:
            account_service = AccountService(session)
            qr_url, expires_at = await account_service.start_qr_login(
                user.id,
                api_id=api_id,
                api_hash=api_hash,
                force_new=True,
            )
    except AuthorizationError as exc:
        await callback.answer(str(exc), show_alert=True)
        return
    finally:
        await _clear_loading(loading_message)

    await state.set_state(AuthStates.waiting_for_qr_status)
    await _send_qr_login_prompt(
        message=callback.message,
        state=state,
        locale=locale,
        qr_url=qr_url,
        expires_at=expires_at,
    )
    await callback.answer()


@router.message(AuthStates.waiting_for_session_string)
async def receive_session_string(message: Message, state: FSMContext) -> None:
    """Connect an account from a Telethon string session."""

    locale = get_settings().default_language
    session_string = (message.text or "").strip()
    await _delete_user_input_safe(message)
    if len(session_string) < 16:
        await _render_wizard_prompt(
            state=state,
            source=message,
            text=translate("auth.invalid_session", locale=locale),
        )
        return

    loading_message = await _show_loading(message, translate("auth.loading_connect_session", locale=locale))
    try:
        user = await _get_or_create_current_user(message)
        async with AsyncSessionFactory() as session:
            account_service = AccountService(session)
            try:
                account = await account_service.connect_account(
                    user.id,
                    AccountConnectRequest(
                        account_label="Telethon session",
                        session_string=session_string,
                    ),
                )
            except (AuthorizationError, PlanLimitError):
                await _render_wizard_prompt(
                    state=state,
                    source=message,
                    text=translate("auth.invalid_session", locale=locale),
                )
                return
    finally:
        await _clear_loading(loading_message)

    state_data = await state.get_data()
    await state.clear()
    prompt_id = state_data.get("wizard_prompt_message_id")
    if prompt_id:
        try:
            await message.bot.delete_message(chat_id=message.chat.id, message_id=prompt_id)
        except Exception:
            pass
    is_admin = message.from_user.id in get_settings().admin_ids
    await _show_ephemeral_result(
        message,
        translate("auth.connect_success", locale=locale, display_name=account.display_name),
        reply_markup=build_main_menu_keyboard(locale, include_admin=is_admin),
    )


@router.message(AuthStates.waiting_for_code)
async def receive_login_code(message: Message, state: FSMContext) -> None:
    """Verify OTP code and continue with 2FA if needed."""

    locale = get_settings().default_language
    await _delete_user_input_safe(message)
    loading_message = await _show_loading(message, translate("auth.loading_verify_code", locale=locale))
    try:
        user = await _get_or_create_current_user(message)
        async with AsyncSessionFactory() as session:
            account_service = AccountService(session)
            try:
                result = await account_service.verify_phone_code(user.id, message.text or "")
            except AuthorizationError as exc:
                if "expired" in str(exc).lower():
                    await _render_wizard_prompt(
                        state=state,
                        source=message,
                        text=translate("auth.code_expired", locale=locale),
                    )
                    await _send_code_for_current_state(message, state, locale, force_resend=True)
                    return
                await _render_wizard_prompt(
                    state=state,
                    source=message,
                    text=translate("auth.code_invalid", locale=locale),
                    reply_markup=otp_actions_keyboard(locale),
                )
                return
    finally:
        await _clear_loading(loading_message)

    if result == "password_required":
        await state.set_state(AuthStates.waiting_for_password)
        await _render_wizard_prompt(
            state=state,
            source=message,
            text=translate("auth.password_required", locale=locale),
        )
        return

    state_data = await state.get_data()
    await state.clear()
    prompt_id = state_data.get("wizard_prompt_message_id")
    if prompt_id:
        try:
            await message.bot.delete_message(chat_id=message.chat.id, message_id=prompt_id)
        except Exception:
            pass
    is_admin = message.from_user.id in get_settings().admin_ids
    await _show_ephemeral_result(
        message,
        translate("auth.connect_success", locale=locale, display_name=result.display_name),
        reply_markup=build_main_menu_keyboard(locale, include_admin=is_admin),
    )


@router.message(AuthStates.waiting_for_password)
async def receive_login_password(message: Message, state: FSMContext) -> None:
    """Complete Telegram login using 2FA password."""

    locale = get_settings().default_language
    await _delete_user_input_safe(message)
    loading_message = await _show_loading(message, translate("auth.loading_verify_password", locale=locale))
    try:
        user = await _get_or_create_current_user(message)
        async with AsyncSessionFactory() as session:
            account_service = AccountService(session)
            try:
                account = await account_service.verify_password(user.id, message.text or "")
            except AuthorizationError:
                await _render_wizard_prompt(
                    state=state,
                    source=message,
                    text=translate("auth.password_invalid", locale=locale),
                )
                return
    finally:
        await _clear_loading(loading_message)

    state_data = await state.get_data()
    await state.clear()
    prompt_id = state_data.get("wizard_prompt_message_id")
    if prompt_id:
        try:
            await message.bot.delete_message(chat_id=message.chat.id, message_id=prompt_id)
        except Exception:
            pass
    is_admin = message.from_user.id in get_settings().admin_ids
    await _show_ephemeral_result(
        message,
        translate("auth.connect_success", locale=locale, display_name=account.display_name),
        reply_markup=build_main_menu_keyboard(locale, include_admin=is_admin),
    )
