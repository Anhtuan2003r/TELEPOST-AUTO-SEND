"""Simple localization loader."""

import json
from functools import lru_cache
from pathlib import Path

from teleflow.app.config import get_settings

LOCALES_DIR = Path(__file__).resolve().parent.parent / "locales"


@lru_cache(maxsize=4)
def load_locale(locale: str) -> dict:
    """Load locale JSON file."""

    path = LOCALES_DIR / f"{locale}.json"
    if not path.exists():
        path = LOCALES_DIR / f"{get_settings().default_language}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def translate(key: str, locale: str | None = None, **kwargs: str) -> str:
    """Resolve a translation key using dot notation."""

    active_locale = locale or get_settings().default_language
    payload = load_locale(active_locale)
    current: dict | str = payload
    for part in key.split("."):
        if not isinstance(current, dict):
            return key
        current = current.get(part, key)
    if isinstance(current, str):
        return current.format(**kwargs)
    return key

