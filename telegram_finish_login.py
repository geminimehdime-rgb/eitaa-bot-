import os
import asyncio
from telethon import TelegramClient
from telethon.sessions import StringSession

async def main():
    client = TelegramClient(
        StringSession(),
        int(os.environ["TELEGRAM_API_ID"]),
        os.environ["TELEGRAM_API_HASH"]
    )

    try:
        await client.connect()

        await client.sign_in(
            phone=os.environ["TELEGRAM_PHONE"],
            code=os.environ["TELEGRAM_CODE"],
            phone_code_hash=os.environ["TELEGRAM_PHONE_CODE_HASH"]
        )

        session = client.session.save()

        with open("telegram_session.txt", "w") as f:
            f.write(session)

        print("[SUCCESS] Telegram login completed.")

    finally:
        await client.disconnect()

asyncio.run(main())
