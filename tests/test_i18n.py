from teleflow.app.core.i18n import translate


def test_translate_existing_key():
    assert translate("welcome.title", locale="en") == "Welcome to TeleFlow"


def test_translate_missing_key_returns_key():
    assert translate("missing.key", locale="vi") == "missing.key"
