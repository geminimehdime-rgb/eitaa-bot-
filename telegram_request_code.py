import os
import asyncio
from telethon import TelegramClient
from telethon.sessions import StringSession

async def main():
    api_id = int(os.environ["TELEGRAM_API_ID"])
    api_hash = os.environ["TELEGRAM_API_HASH"]
    phone = os.environ["TELEGRAM_PHONE"]

    client = TelegramClient(StringSession(), api_id, api_hash)

    await client.connect()
    sent = await client.send_code_request(phone)

    print("کد ورود به تلگرام ارسال شد.")
    print("PHONE_CODE_HASH=" + sent.phone_code_hash)

    await client.disconnect()

asyncio.run(main())
