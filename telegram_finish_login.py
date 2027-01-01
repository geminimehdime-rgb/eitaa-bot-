import os
import asyncio
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import SessionPasswordNeededError
from cryptography.fernet import Fernet

async def main():
    client = TelegramClient(
        StringSession(),
        int(os.environ["TELEGRAM_API_ID"]),
        os.environ["TELEGRAM_API_HASH"]
    )

    try:
        await client.connect()

        try:
            await client.sign_in(
                phone=os.environ["TELEGRAM_PHONE"],
                code=os.environ["TELEGRAM_CODE"],
                phone_code_hash=os.environ["TELEGRAM_PHONE_CODE_HASH"]
            )
        except SessionPasswordNeededError:
            password = os.environ.get("TELEGRAM_PASSWORD")
            if not password:
                raise RuntimeError("Two-step verification password is required.")
            await client.sign_in(password=password)

        session = client.session.save()

        key = os.environ["SESSION_ENCRYPTION_KEY"].encode()
        encrypted = Fernet(key).encrypt(session.encode())

        with open("telegram_session.enc", "wb") as f:
            f.write(encrypted)

        print("[SUCCESS] Login completed. Encrypted session created.")

    finally:
        await client.disconnect()

asyncio.run(main())
