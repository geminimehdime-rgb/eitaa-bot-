import asyncio
import json
import os
import re
from pyeitaa import EitaaClient, StringSession, functions

SESSION = "1eyJ0IjogIjQ1MjYuYzlhY2UwNjZmZi4xYjcyNzk2XzU0MTY1MDYyIiwgImkiOiAiNjE2NDYzbXliZjg5c3MxX193ZWIifQ=="

SOURCE_CHANNELS = [
    "@Squad_iran",
    "@irDefender",
    "@IRAN_DIDEHBAN",
    "@akharinkhabar",
    "@inter_pashmam",
    "@NewsRooz",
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

AKHBARAPKH_KEYWORDS = [
    "تعطیل", "غیرحضوری", "غیر حضوری", "حضوری", "دورکاری",
    "دور کاری", "مدارس", "ادارات", "کارکنان", "دانش‌آموزان",
    "دانش آموزان", "آموزش و پرورش", "کلاس", "کلاس‌ها",
    "امتحان", "آزمون", "برف", "بارش", "سرد", "سرمای",
    "مجازی", "غیرحضوری شد", "تعطیل شد", "سرما", "انرژی",
    "آلودگی هوا", "آلودگی", "شاخص", "مقطع ابتدایی",
    "پیش‌دبستانی", "مهدکودک", "دانشگاه", "ترم", "کرمان",
    "تهران", "البرز", "اصفهان", "سمنان", "کارون", "خوزستان",
]

AD_KEYWORDS = [
    "قرعه‌کشی", "قرعه کشی", "هدیه", "تبلیغات", "کد قرعه",
    "پشتیبانی", "Laodice", "جایزه", "برنده", "کد شماره",
    "اسکواد", "بازدید", "کامنت", "دیدگاه", "ری اکشن",
    "ری‌اکشن", "واکنش", "پست", "تعامل", "عملکرد",
    "فوتبال", "ورزش", "لیگ", "بازی", "گل", "تراکتور",
    "نساجی", "بلینگام", "رکورد",
]

SHORT_CHANNELS = {
    "@akharinkhabar": 1,
    "@IRAN_DIDEHBAN": 1,
    "@inter_pashmam": 1,
    "@Squad_iran": 2,
    "@irDefender": 2,
    "@NewsRooz": 2,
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


def is_ad(text):
    if not text:
        return False
    return any(kw in text for kw in AD_KEYWORDS)


def is_relevant(text):
    if not text:
        return False
    if is_ad(text):
        return False
    return any(kw in text for kw in WAR_KEYWORDS) or any(kw in text for kw in AKHBARAPKH_KEYWORDS)


def summarize_text(text, max_sentences=2):
    if not text or len(text.strip()) < 50:
        return text

    sentences = re.split(r'[.!?؟۔\n]+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 10]
    if len(sentences) <= max_sentences:
        return text

    words = re.findall(r'\w+', text)
    freq = {}
    for w in words:
        freq[w] = freq.get(w, 0) + 1

    scored = []
    for s in sentences:
        score = sum(freq.get(w, 0) for w in re.findall(r'\w+', s))
        scored.append((score, s))

    scored.sort(reverse=True)
    top = set(s for _, s in scored[:max_sentences])
    result = [s for s in sentences if s in top]
    return '. '.join(result) + '.'


def strip_links_and_junk(body):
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
    result = DOMAIN_PATTERN.sub("", result)
    return result


def process_text(text, max_sentences=2):
    if not text:
        return ""
    lines = text.rstrip().split("\n")
    if len(lines) > 1:
        lines = lines[:-1]
    body = "\n".join(lines).strip()

    body = strip_links_and_junk(body)
    body = re.sub(r"#[^\s#]+", "", body)

    body = summarize_text(body, max_sentences=max_sentences)

    clean_lines = [l.strip() for l in body.split("\n") if l.strip()]
    body = "\n".join(clean_lines)

    return f"{body}\n\n{TARGET_TAG}"


async def send_media_with_retry(client, channel, file_path, caption, max_retries=3):
    """ارسال مدیا با تلاش مجدد در صورت RETRY_LIMIT"""
    for attempt in range(1, max_retries + 1):
        try:
            await client.send_file(channel, file_path, caption=caption)
            return True
        except Exception as e:
            err_str = str(e)
            if "RETRY_LIMIT" in err_str or "523" in err_str:
                wait = 5 * attempt
                print(f"RETRY_LIMIT در ارسال مدیا (تلاش {attempt}/{max_retries}) — {wait} ثانیه صبر...")
                await asyncio.sleep(wait)
            else:
                print(f"خطای غیرمنتظره در send_file: {e}")
                return False
    print(f"ارسال مدیا پس از {max_retries} تلاش ناموفق بود")
    return False


async def _main():
    print("شروع")
    os.makedirs(TEMP_DIR, exist_ok=True)

    state = load_state()
    session_str = state.get("session") or SESSION

    client = EitaaClient(StringSession(session_str), receive_updates=False)
    await client.connect()
    print("متصل شد")

    try:
        state["session"] = client.session.save()
        save_state(state)
    except Exception as e:
        print(f"خطا در ذخیره session: {e}")

    for ch in SOURCE_CHANNELS:
        print(f"پردازش {ch}")
        try:
            last_id = state.get(ch, 0)
            limit = 3 if ch == "@akharinkhabar" else 5

            peer = await client.get_input_entity(ch)
            result = await client(functions.messages.GetHistoryRequest(
                peer=peer,
                limit=limit,
                offset_id=0,
                offset_date=None,
                add_offset=0,
                max_id=0,
                min_id=0,
                hash=0
            ))
            new_msgs = [m for m in result.messages if m.id > last_id]
            new_msgs.sort(key=lambda m: m.id)

            for msg in new_msgs:
                text = msg.message or ""

                if not is_relevant(text):
                    state[ch] = msg.id
                    print(f"غیرمرتبط/تبلیغ، رد شد از {ch} id={msg.id}")
                    continue

                max_sent = SHORT_CHANNELS.get(ch, 2)
                new_text = process_text(text, max_sentences=max_sent)

                if not new_text.strip() or new_text.strip() == TARGET_TAG.strip():
                    state[ch] = msg.id
                    print(f"بعد از حذف لینک خالی شد، رد شد از {ch} id={msg.id}")
                    continue

                try:
                    if msg.media:
                        file_path = os.path.join(TEMP_DIR, f"{msg.id}.jpg")
                        downloaded = await client.download_media(msg, file=file_path)
                        if downloaded:
                            sent = await send_media_with_retry(client, TARGET_CHANNEL, downloaded, new_text)
                            if not sent:
                                if new_text.strip():
                                    try:
                                        await client.send_message(TARGET_CHANNEL, new_text)
                                        await asyncio.sleep(3)
                                    except Exception as msg_err:
                                        print(f"خطا در send_message {ch} id={msg.id}: {msg_err}")
                            await asyncio.sleep(3)
                            try:
                                os.remove(downloaded)
                            except Exception:
                                pass
                        elif new_text.strip():
                            await client.send_message(TARGET_CHANNEL, new_text)
                            await asyncio.sleep(3)
                    elif new_text.strip():
                        await client.send_message(TARGET_CHANNEL, new_text)
                        await asyncio.sleep(3)

                    state[ch] = msg.id
                    print(f"ارسال شد از {ch} -> id={msg.id}")

                except Exception as inner_e:
                    print(f"خطا در ارسال {ch} id={msg.id}: {inner_e}")
                    state[ch] = msg.id

            save_state(state)

        except Exception as e:
            print(f"خطا در {ch}: {e}")
            save_state(state)

    save_state(state)

    try:
        await asyncio.wait_for(client.disconnect(), timeout=10)
    except asyncio.TimeoutError:
        print("disconnect تایم‌اوت شد")
    except Exception as e:
        print(f"خطا در disconnect: {e}")
    print("پایان")


async def main():
    try:
        await asyncio.wait_for(_main(), timeout=600)
    except asyncio.TimeoutError:
        print("کل اسکریپت بیش از 10 دقیقه طول کشید")


asyncio.run(main())
