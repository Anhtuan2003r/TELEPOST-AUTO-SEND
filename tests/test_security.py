from cryptography.fernet import Fernet

from teleflow.app.core.security import SessionCipher


def test_session_cipher_roundtrip(monkeypatch):
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("SESSION_ENCRYPTION_KEY", key)
    cipher = SessionCipher(key)

    encrypted = cipher.encrypt("sample-session")

    assert encrypted != "sample-session"
    assert cipher.decrypt(encrypted) == "sample-session"
