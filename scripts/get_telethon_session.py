"""Generate a Telethon string session locally."""

from telethon.sync import TelegramClient
from telethon.sessions import StringSession


def main() -> None:
    api_id = int(input("API ID: ").strip())
    api_hash = input("API HASH: ").strip()

    with TelegramClient(StringSession(), api_id, api_hash) as client:
        print("\nTelethon session string:\n")
        print(client.session.save())


if __name__ == "__main__":
    main()
