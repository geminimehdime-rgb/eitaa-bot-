import asyncio
import json
import os
import re
import subprocess
from pyeitaa import EitaaClient, StringSession

SESSION = os.environ.get(
    "EITAA_SESSION",
    "1eyJ0IjogImI5MjMuN2NiMTBjOGVmOC4xYjU2ZGM1XzU0MTY1MDYyIiwgImkiOiAiNjE2NDYzbXk5dzRraDMxX193ZWIifQ=="
)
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

PCAS_PATH = r"C:\Users\Tarahan\AppData\Local\Python\pythoncore-3.15-64\Scripts\pcas.exe"

LINK_PATTERN = re.compile(r"https?://\S+|www\.\S+")

# فیلتر موضوعی عمومی (جنگ/سیاست/امنیت)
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

# فیلتر ویژه کانال @akhbarapkh: فقط اخبار تعطیلی/غیرحضوری/حضوری/دورکاری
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


def _truncate_sentence(s, max_chars=100):
    if len(s) <= max_chars:
        return s
    cut = s[:max_chars]
    last_space = cut.rfind(" ")
    if last_space > 40:
        return cut[:last_space].rstrip() + "..."
    return cut.rstrip() + "..."


def casualize_text(text):
    if not text:
        return text
    try:
        result = subprocess.run(
            [PCAS_PATH, "-"],
            input=text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout
        if result.stderr:
            print(f"خطای pcas: {result.stderr.strip()}")
        return text
    except FileNotFoundError:
        print(f"pcas پیدا نشد در: {PCAS_PATH}")
        return text
    except Exception as e:
        print(f"خطای pcas: {e}")
        return text


def strip_links_and_junk(body):
    """حذف خطوط لینک‌دار، ایموجی‌های اضافه و خطوط کوتاه بی‌معنی"""
    lines = body.split("\n")
    clean = []
    for l in lines:
        s = l.strip()
        if not s:
            continue
        # حذف خطوطی که لینک دارن
        if LINK_PATTERN.search(s):
            continue
        # حذف خطوطی که فقط ایموجی/فلش/نقطه هستن
        if re.fullmatch(r"[\W_]+", s):
            continue
        # حذف خطوط خیلی کوتاه
        if len(s) < 4:
            continue
        clean.append(s)
    return "\n".join(clean)


def process_text(text, max_sentences=2):
    if not text:
        return ""
    # حذف آخرین خط (تگ مبدأ)
    lines = text.rstrip().split("\n")
    if len(lines) > 1:
        lines = lines[:-1]
    body = "\n".join(lines).strip()

    # حذف لینک‌ها و خطوط اضافه
    body = strip_links_and_junk(body)

    # حذف هشتگ‌ها
    body = re.sub(r"#[^\s#]+", "", body)

    # کوتاه‌سازی
    body = summarize_text(body, max_sentences=max_sentences, max_sentence_chars=100)
    body = casualize_text(body)

    clean_lines = [l.strip() for l in body.split("\n") if l.strip()]
    body = "\n".join(clean_lines)

    return f"{body}\n\n{TARGET_TAG}"


async def main():
    os.makedirs(TEMP_DIR, exist_ok=True)
    client = EitaaClient(StringSession(SESSION))
    await client.connect()
    state = load_state()

    for ch in SOURCE_CHANNELS:
        try:
            last_id = state.get(ch, 0)
            new_msgs = []

            async for m in client.iter_messages(ch, limit=20):
                if m.id > last_id:
                    new_msgs.append(m)

            new_msgs.sort(key=lambda m: m.id)

            for msg in new_msgs:
                text = msg.text or ""

                # فیلتر لینک: اگه کل پیام لینک بود، رد کن
                if has_link(text):
                    state[ch] = msg.id
                    print(f"لینک داشت، رد شد از {ch} id={msg.id}")
                    continue

                # فیلتر موضوعی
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
                    await asyncio.sleep(2)

                except Exception as inner_e:
                    print(f"خطا در ارسال {ch} id={msg.id}: {inner_e}")

            if ch not in state:
                async for m in client.iter_messages(ch, limit=1):
                    state[ch] = m.id
                    break

        except Exception as e:
            print(f"خطا در {ch}: {e}")

    save_state(state)
    await client.disconnect()


asyncio.run(main())