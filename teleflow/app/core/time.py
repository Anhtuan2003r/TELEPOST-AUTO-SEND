"""Time and delay helpers."""

import random
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from teleflow.app.config import get_settings


def utc_now() -> datetime:
    """Return timezone-aware UTC now."""

    return datetime.now(timezone.utc)


def app_timezone() -> ZoneInfo:
    """Return the configured application timezone."""

    return ZoneInfo(get_settings().default_timezone)


def app_now() -> datetime:
    """Return timezone-aware now in the configured application timezone."""

    return datetime.now(app_timezone())


def to_app_timezone(value: datetime) -> datetime:
    """Convert a datetime to the configured application timezone."""

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(app_timezone())


def choose_delay(min_seconds: int, max_seconds: int) -> int:
    """Choose fixed or random delay."""

    if min_seconds >= max_seconds:
        return min_seconds
    return random.randint(min_seconds, max_seconds)
