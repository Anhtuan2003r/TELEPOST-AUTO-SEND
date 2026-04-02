"""Typed application configuration."""

from functools import lru_cache
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="development", alias="APP_ENV")
    app_debug: bool = Field(default=True, alias="APP_DEBUG")
    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")

    bot_token: str = Field(default="", alias="BOT_TOKEN")
    admin_session_string: str = Field(default="", alias="ADMIN_SESSION_STRING")
    admin_bot_user_ids: list[int] = Field(default_factory=list, alias="ADMIN_BOT_USER_IDS")
    spam_message: str = Field(default="San pham dinh cao! Lien he ngay tai @Admin nhe!", alias="SPAM_MESSAGE")
    search_keywords: str = Field(default="meme, memecoin, crypto", alias="SEARCH_KEYWORDS")
    discovery_is_running: bool = Field(default=False, alias="DISCOVERY_IS_RUNNING")
    telegram_api_id: int = Field(default=0, alias="TELEGRAM_API_ID")
    telegram_api_hash: str = Field(default="", alias="TELEGRAM_API_HASH")

    min_coin_age_hours: float = Field(default=1.0, alias="MIN_COIN_AGE_HOURS")
    max_coin_age_hours: float = Field(default=24.0, alias="MAX_COIN_AGE_HOURS")

    database_url: str = Field(
        default="sqlite+aiosqlite:///./teleflow.db",
        alias="DATABASE_URL",
    )
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

    secret_key: str = Field(default="change_me", alias="SECRET_KEY")
    session_encryption_key: str = Field(
        default="replace_with_fernet_key",
        alias="SESSION_ENCRYPTION_KEY",
    )

    default_language: str = Field(default="vi", alias="DEFAULT_LANGUAGE")
    default_timezone: str = Field(default="Asia/Ho_Chi_Minh", alias="DEFAULT_TIMEZONE")
    scheduler_backend: str = Field(default="apscheduler", alias="SCHEDULER_BACKEND")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    use_pyrogram_adapter: bool = Field(default=False, alias="USE_PYROGRAM_ADAPTER")
    enable_payments: bool = Field(default=False, alias="ENABLE_PAYMENTS")
    enable_referrals: bool = Field(default=False, alias="ENABLE_REFERRALS")
    enable_proxy: bool = Field(default=True, alias="ENABLE_PROXY")

    @field_validator("admin_bot_user_ids", mode="before")
    @classmethod
    def _parse_admin_ids(cls, value: Any) -> list[int]:
        if isinstance(value, list):
            return [int(item) for item in value]
        if isinstance(value, int):
            return [value]
        if isinstance(value, str):
            return [int(item.strip()) for item in value.split(",") if item.strip()]
        return []

    @property
    def admin_ids(self) -> list[int]:
        return self._parse_admin_ids(self.admin_bot_user_ids)


@lru_cache
def get_settings() -> Settings:
    """Return a cached settings object."""

    return Settings()
