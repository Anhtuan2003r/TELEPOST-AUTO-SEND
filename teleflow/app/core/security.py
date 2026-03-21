"""Security helpers for encrypting secrets."""

from cryptography.fernet import Fernet, InvalidToken

from teleflow.app.config import get_settings
from teleflow.app.core.exceptions import AuthorizationError


class SessionCipher:
    """Encrypt and decrypt Telegram session strings."""

    def __init__(self, key: str | None = None) -> None:
        settings = get_settings()
        self._fernet = Fernet((key or settings.session_encryption_key).encode())

    def encrypt(self, raw_value: str) -> str:
        """Encrypt a session string."""

        return self._fernet.encrypt(raw_value.encode()).decode()

    def decrypt(self, encrypted_value: str) -> str:
        """Decrypt a session string."""

        try:
            return self._fernet.decrypt(encrypted_value.encode()).decode()
        except InvalidToken as exc:
            raise AuthorizationError("Invalid encrypted session payload.") from exc

