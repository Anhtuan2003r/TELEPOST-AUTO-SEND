"""Localization service."""

from teleflow.app.core.i18n import translate


class LocalizationService:
    """Resolve translated strings for UI flows."""

    def text(self, key: str, locale: str = "vi", **kwargs: str) -> str:
        return translate(key, locale=locale, **kwargs)

