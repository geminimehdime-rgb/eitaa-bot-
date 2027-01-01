
import asyncio
import os
from telethon import TelegramClient
from telethon.sessions import StringSession


async def main():
    api_id = os.getenv("TELEGRAM_API_ID")
    api_hash = os.getenv("TELEGRAM_API_HASH")

    if not api_id or not api_hash:
        raise RuntimeError("Telegram API credentials are missing")

    client = TelegramClient(
        StringSession(),
        int(api_id),
        api_hash,
        connection_retries=2,
        timeout=15
    )

    try:
        print("[TEST] Connecting to Telegram MTProto...")

        await client.connect()

        print("[SUCCESS] GitHub connected to Telegram!")
        print(
            "[AUTH] Account authorized:",
            await client.is_user_authorized()
        )

    except Exception as e:
        print("[FAILED] Telegram connection:", repr(e))
        raise

    finally:
        if client.is_connected():
            await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
