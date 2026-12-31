import asyncio
import json
import os
import re
from pyeitaa import EitaaClient, StringSession, functions

SESSION = os.environ.get("EITAA_SESSION", "1eyJ0IjogIjQ1MjYuYzlhY2UwNjZmZi4xYjcyNzk2XzU0MTY1MDYyIiwgImkiOiAiNjE2NDYzbXliZjg5c3MxX193ZWIifQ==")

SOURCE_CHANNELS = [
    "@Squad_iran",
    "@irDefender",
    "@IRAN_DIDEHBAN",
    "@akharinkhabar",
    "@inter_pashmam",
    "@akhbarapkh",
]
TARGET_CHANNEL = "@iran_news_ET"
TARGET_TAG = "•@iran_news_ET |#Bot"
STATE_FILE = "state.json"
TEMP_DIR = "temp_media"

LINK_PATTERN = re.compile(r"https?://\S+|www\.\S+")
DOMAIN_PATTERN = re.compile(r"\b[\w.-]+\.(com|net|org|co|io|me|info|xyz)\b", re.IGNORECASE)

WAR_KEYWORDS = [
    "جنگ", "ایران", "آمریکا", "امریکا", "کوبا", "نفتکش",
    "تنگه هرمز", "هرمز", "گاز", "رئیس جمهور", "رئیس‌جمهور",
    "نفت", "ترامپ", "اسرائیل", "غزه", "لبنان", "سوریه",
    "عراق", "تحریم", "موشک", "هسته‌ای", "مذاکره",
    "انفجار", "حمله", "ترور", "شهادت", "کشته", "مجروح",
    "سپاه", "ارتش", "پدافند", "راکت", "پهپاد", "پهباد", "ناو",
    "بندر", "فجیره", "یمن", "حوثی", "فلسطین", "قدس",
    "نتانیاهو", "بایدن", "پوتین", "روسیه", "چین",
    "اوکراین", "ناتو", "آتش‌بس", "صلح", "مذاکرات",
    "جنگنده", "بمب", "آتش‌سوزی", "آتش سوزی", "دود",
    "وزیر دفاع", "فرمانده", "رزمنده", "شهید",
]

SHORT_CHANNELS = {
    "@akharinkhabar": 1,
    "@IRAN_DIDEHBAN": 1,
    "@inter_pashmam": 1,
    "@Squad_iran": 2,
    "@irDefender": 2,
    "@akhbarapkh": 2,
}


def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def has_link(text):
    return bool(LINK_PATTERN.search(text or ""))


def is_war_related(text):
    if not text:
        return False
    return any(kw in text for kw in WAR_KEYWORDS)


def clean_text(body):
    lines = body.split("\n")
    clean = []
    for l in lines:
        s = l.strip()
        if not s:
            continue
        if LINK_PATTERN.search(s):
            continue
        if DOMAIN_PATTERN.search(s):
            continue
        if re.fullmatch(r"[\W_]+", s):
            continue
        if len(s) < 4:
            continue
        clean.append(s)
    result = "\n".join(clean)
    return DOMAIN_PATTERN.sub("", result)


def process_text(text, max_sentences=2):
    if not text:
        return ""
    lines = text.rstrip().split("\n")
    if len(lines) > 1:
        lines = lines[:-1]
    body = "\n".join(lines).strip()
    body = clean_text(body)
    body = re.sub(r"#[^\s#]+", "", body)
    # خلاصه‌سازی ساده
    sentences = re.split(r'[.!?؟۔\n]+', body)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 10]
    if len(sentences) > max_sentences:
        sentences = sentences[:max_sentences]
    body = '. '.join(sentences)
    return f"{body}\n\n{TARGET_TAG}"


async def _main():
    print("شروع")
    os.makedirs(TEMP_DIR, exist_ok=True)
    client = EitaaClient(StringSession(SESSION), receive_updates=False)
    await client.connect()

    state = load_state()

    for ch in SOURCE_CHANNELS:
        try:
            last_id = state.get(ch, 0)
            limit = 3 if ch == "@akharinkhabar" else 5

            peer = await client.get_input_entity(ch)
            result = await client(functions.messages.GetHistoryRequest(
                peer=peer, limit=limit, offset_id=0, offset_date=None,
                add_offset=0, max_id=0, min_id=0, hash=0
            ))
            new_msgs = [m for m in result.messages if m.id > last_id]
            new_msgs.sort(key=lambda m: m.id)

            for msg in new_msgs:
                text = msg.message or ""
                if has_link(text):
                    state[ch] = msg.id
                    print(f"لینک داشت، رد شد از {ch} id={msg.id}")
                    continue
                if not is_war_related(text):
                    state[ch] = msg.id
                    print(f"غیرمرتبط، رد شد از {ch} id={msg.id}")
                    continue

                max_sent = SHORT_CHANNELS.get(ch, 2)
                new_text = process_text(text, max_sentences=max_sent)

                try:
                    if msg.media:
                        file_path = os.path.join(TEMP_DIR, f"{msg.id}.jpg")
                        downloaded = await client.download_media(msg, file=file_path)
                        if downloaded:
                            await client.send_file(TARGET_CHANNEL, downloaded, caption=new_text)
                            try:
                                os.remove(downloaded)
                            except Exception:
                                pass
                        elif new_text.strip():
                            await client.send_message(TARGET_CHANNEL, new_text)
                    elif new_text.strip():
                        await client.send_message(TARGET_CHANNEL, new_text)

                    state[ch] = msg.id
                    print(f"ارسال شد از {ch} -> id={msg.id}")
                    await asyncio.sleep(1)

                except Exception as inner_e:
                    print(f"خطا در ارسال {ch} id={msg.id}: {inner_e}")
                    state[ch] = msg.id

            save_state(state)

        except Exception as e:
            print(f"خطا در {ch}: {e}")
            save_state(state)

    save_state(state)
    await client.disconnect()
    print("پایان")


asyncio.run(_main())
