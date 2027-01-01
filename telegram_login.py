
import os
import asyncio
from telethon import TelegramClient
from telethon.sessions import StringSession

async def main():
    api_id = int(os.environ["TELEGRAM_API_ID"])
    api_hash = os.environ["TELEGRAM_API_HASH"]
    phone = os.environ["TELEGRAM_PHONE"]
    code = os.environ["TELEGRAM_CODE"]

    client = TelegramClient(
        StringSession(),
        api_id,
        api_hash
    )

    try:
        await client.connect()

        result = await client.send_code_request(phone)

        print("CODE_HASH=" + result.phone_code_hash)

        await client.sign_in(
            phone=phone,
            code=code,
            phone_code_hash=result.phone_code_hash
        )

        session = client.session.save()

        with open("telegram_session.txt", "w") as f:
            f.write(session)

        print("[SUCCESS] Telegram session created.")

    finally:
        await client.disconnect()

asyncio.run(main())
