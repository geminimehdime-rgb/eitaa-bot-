import asyncio
import json
import os
import re
from pyeitaa import EitaaClient, StringSession

SESSION = "1eyJ0IjogImI5MjMuN2NiMTBjOGVmOC4xYjU2ZGM1XzU0MTY1MDYyIiwgImkiOiAiNjE2NDYzbXk5dzRraDMxX193ZWIifQ=="

SOURCE_CHANNELS = [
    "@Squad_iran",
    "@irDefender",
    "@IRAN_DIDEHBAN",
    "@akharinkhabar",
    "@inter_pashmam",
    "@akhbarapkh",
]
TARGET_CHANNEL = "@mnmnkgj"
TARGET_TAG = "•@iran_news_ET |#Bot"
STATE_FILE = "state.json"
TEMP_DIR = "temp_media"

LINK_PATTERN = re.compile(r"https?://\S+|www\.\S+")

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


def is_akhbarapkh_related(text):
    if not text:
        return False
    return any(kw in text for kw in AKHBARAPKH_KEYWORDS)


def _truncate_sentence(s, max_chars=100):
    if len(s) <= max_chars:
        return s
    cut = s[:max_chars]
    last_space = cut.rfind(" ")
    if last_space > 40:
        return cut[:last_space].rstrip() + "..."
    return cut.rstrip() + "..."


def summarize_text(text, max_sentences=2, max_sentence_chars=100):
    if not text or len(text.strip()) < 50:
        return text

    sentences = re.split(r'[.!?؟۔\n]+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 10]
    if len(sentences) <= max_sentences:
        return ' '.join(_truncate_sentence(s, max_sentence_chars) for s in sentences)

    words = re.findall(r'\w+', text)
    freq = {}
    for w in words:
        freq[w] = freq.get(w, 0) + 1

    scored = []
    for s in sentences:
        score = sum(freq.get(w, 0) for w in re.findall(r'\w+', s))
        length_penalty = len(s) / 100
        scored.append((score / length_penalty if length_penalty > 0 else score, s))

    scored.sort(reverse=True)
    top = set(s for _, s in scored[:max_sentences])
    result = [s for s in sentences if s in top]
    result = [_truncate_sentence(s, max_sentence_chars) for s in result]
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
        if re.fullmatch(r"[\W_]+", s):
            continue
        if len(s) < 4:
            continue
        clean.append(s)
    return "\n".join(clean)


def process_text(text, max_sentences=2):
    if not text:
        return ""
    lines = text.rstrip().split("\n")
    if len(lines) > 1:
        lines = lines[:-1]
    body = "\n".join(lines).strip()

    body = strip_links_and_junk(body)
    body = re.sub(r"#[^\s#]+", "", body)

    body = summarize_text(body, max_sentences=max_sentences, max_sentence_chars=100)

    clean_lines = [l.strip() for l in body.split("\n") if l.strip()]
    body = "\n".join(clean_lines)

    return f"{body}\n\n{TARGET_TAG}"


async def _main():
    print("۱. شروع")
    os.makedirs(TEMP_DIR, exist_ok=True)
    client = EitaaClient(StringSession(SESSION))
    print("۲. در حال اتصال...")
    await client.connect()
    print("۳. متصل شد")

    if not await client.is_user_authorized():
        print("session نامعتبر است")
        try:
            await asyncio.wait_for(client.disconnect(), timeout=10)
        except Exception:
            pass
        return

    state = load_state()
    print("۴. state بارگذاری شد")

    for ch in SOURCE_CHANNELS:
        print(f"۵. پردازش {ch}")
        try:
            last_id = state.get(ch, 0)
            limit = 3 if ch == "@akharinkhabar" else 5

            async def fetch():
                msgs = []
                async for m in client.iter_messages(ch, limit=limit):
                    if m.id > last_id:
                        msgs.append(m)
                return msgs

            try:
                new_msgs = await asyncio.wait_for(fetch(), timeout=30)
            except asyncio.TimeoutError:
                print(f"تایم‌اوت در دریافت {ch}")
                continue

            new_msgs.sort(key=lambda m: m.id)

            for msg in new_msgs:
                text = msg.text or ""

                if has_link(text):
                    state[ch] = msg.id
                    print(f"لینک داشت، رد شد از {ch} id={msg.id}")
                    continue

                if ch == "@akhbarapkh":
                    if not is_akhbarapkh_related(text):
                        state[ch] = msg.id
                        print(f"غیرمرتبط (تعطیلی)، رد شد از {ch} id={msg.id}")
                        continue
                else:
                    if not is_war_related(text):
                        state[ch] = msg.id
                        print(f"غیرمرتبط، رد شد از {ch} id={msg.id}")
                        continue

                max_sent = SHORT_CHANNELS.get(ch, 2)
                new_text = process_text(text, max_sentences=max_sent)

                try:
                    if msg.media:
                        file_path = await msg.download_media(file=TEMP_DIR)
                        if file_path:
                            await client.send_file(TARGET_CHANNEL, file_path, caption=new_text)
                            try:
                                os.remove(file_path)
                            except Exception:
                                pass
                    elif new_text.strip():
                        await client.send_message(TARGET_CHANNEL, new_text)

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
        print("کل اسکریپت بیش از ۱۰ دقیقه طول کشید")


asyncio.run(main())
