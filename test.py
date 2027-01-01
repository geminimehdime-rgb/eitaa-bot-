
import asyncio
import json
import os
import re
import logging
import mimetypes

from pathlib import Path
from collections import Counter

from pyeitaa import EitaaClient, StringSession, functions


# ==========================================
# SETTINGS
# ==========================================

SESSION = os.getenv("EITAA_SESSION", "").strip()

SOURCE_CHANNELS = [
    "@Squad_iran",
    "@irDefender",
    "@IRAN_DIDEHBAN",
    "@inter_pashmam",
    "@NewsRooz",
    "@didebaanir",
    
    "@jaarchi",
    "@enecastv",
    "@foqeserri",
    "@MEDIA_NEWS_OFFICIAL",
    "@AkhbareFori",
    "@rasadmilitary",
]

TARGET_CHANNEL = "@iran_news_ET"
TARGET_TAG = "•@iran_news_ET | #Bot"

STATE_FILE = "state.json"
TEMP_DIR = "temp_media"

MESSAGE_LIMIT = 10
SEND_DELAY = 3
MAX_RETRIES = 3


# ==========================================
# KEYWORDS
# ==========================================

WAR_KEYWORDS = [
    "جنگ", "ایران", "آمریکا", "امریکا", "کوبا",
    "نفتکش", "تنگه هرمز", "هرمز", "گاز",
    "رئیس جمهور", "رئیس‌جمهور", "نفت", "ترامپ",
    "اسرائیل", "غزه", "لبنان", "سوریه", "عراق",
    "تحریم", "موشک", "هسته‌ای", "مذاکره",
    "انفجار", "حمله", "ترور", "شهادت", "کشته",
    "مجروح", "سپاه", "ارتش", "پدافند", "راکت",
    "پهپاد", "پهباد", "ناو", "بندر", "فجیره",
    "یمن", "حوثی", "فلسطین", "قدس", "نتانیاهو",
    "بایدن", "پوتین", "روسیه", "چین", "اوکراین",
    "ناتو", "آتش‌بس", "صلح", "مذاکرات",
    "جنگنده", "بمب", "آتش‌سوزی", "آتش سوزی",
    "دود", "وزیر دفاع", "فرمانده", "رزمنده", "شهید",
]

SCHOOL_KEYWORDS = [
    "تعطیل", "غیرحضوری", "غیر حضوری", "حضوری",
    "دورکاری", "دور کاری", "مدارس", "ادارات",
    "کارکنان", "دانش‌آموزان", "دانش آموزان",
    "آموزش و پرورش", "کلاس", "کلاس‌ها",
    "امتحان", "آزمون", "برف", "بارش", "سرد",
    "سرمای", "مجازی", "سرما", "انرژی",
    "آلودگی هوا", "آلودگی", "شاخص",
    "مقطع ابتدایی", "پیش‌دبستانی", "مهدکودک",
    "دانشگاه", "ترم", "کرمان", "تهران",
    "البرز", "اصفهان", "سمنان", "کارون", "خوزستان",
]

AD_KEYWORDS = [
    "قرعه‌کشی", "قرعه کشی", "هدیه", "تبلیغات",
    "کد قرعه", "پشتیبانی", "Laodice", "جایزه",
    "برنده", "کد شماره", "اسکواد", "بازدید",
    "کامنت", "دیدگاه", "ری اکشن", "ری‌اکشن",
    "واکنش", "پست", "تعامل", "عملکرد",
    "فوتبال", "ورزش", "لیگ", "بازی", "گل",
    "تراکتور", "نساجی", "بلینگام", "رکورد",
]

SHORT_CHANNELS = {
    "@akharinkhabar": 1,
    "@didebaanir": 1,
    "@IRAN_DIDEHBAN": 1,
    "@inter_pashmam": 1,
    "@Squad_iran": 2,
    "@irDefender": 2,
    "@NewsRooz": 2,
    "@jaarchi": 2,
    "@enecastv": 2,
    "@foqeserri": 2,
    "@MEDIA_NEWS_OFFICIAL": 2,
    "@AkhbareFori": 1,
    "@rasadmilitary": 2,
}


# ==========================================
# REGEX
# ==========================================

LINK_PATTERN = re.compile(
    r"(?:https?://|www\.)[^\s<>]+",
    re.IGNORECASE
)

DOMAIN_PATTERN = re.compile(
    r"(?<![@\w])"
    r"(?:[a-zA-Z0-9-]+\.)+"
    r"(?:com|net|org|ir|co|io|me|info|xyz|app|"
    r"online|site|dev|tv|ru|uk|de|tr)"
    r"(?:/[^\s]*)?",
    re.IGNORECASE
)

# این دو الگو برای حذف آیدی و هشتگ هستند
MENTION_PATTERN = re.compile(
    r"(?<![\w])@[A-Za-z0-9_]{3,}"
)

HASHTAG_PATTERN = re.compile(
    r"(?<!\w)#[\w\u0600-\u06FF]+"
)


# ==========================================
# LOGGING
# ==========================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

log = logging.getLogger("EITAA_BOT")


# ==========================================
# STATE
# ==========================================

def load_state():

    if not os.path.exists(STATE_FILE):
        return {}

    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)

        return data if isinstance(data, dict) else {}

    except Exception as e:
        log.error("State load error: %s", e)
        return {}


def save_state(state):

    temp = STATE_FILE + ".tmp"

    with open(temp, "w", encoding="utf-8") as f:
        json.dump(
            state,
            f,
            ensure_ascii=False,
            indent=2
        )

    os.replace(temp, STATE_FILE)


# ==========================================
# HIDDEN LINK DETECTION
# ==========================================

def has_hidden_link(msg):

    for attr in ("entities", "caption_entities"):

        entities = getattr(msg, attr, None) or []

        for entity in entities:

            entity_type = type(entity).__name__.lower()

            # لینک مخفی متصل به متن
            if "texturl" in entity_type:
                return True

            if "textlink" in entity_type:
                return True

            # لینک مستقیم در entity
            if getattr(entity, "url", None):
                return True

    return False


def has_button_link(msg):

    markup = getattr(msg, "reply_markup", None)

    if not markup:
        return False

    for row in getattr(markup, "rows", []) or []:

        for button in getattr(row, "buttons", []) or []:

            if getattr(button, "url", None):
                return True

            if "url" in type(button).__name__.lower():
                return True

    return False


def has_linked_content(msg):

    text = getattr(msg, "message", None) or ""

    # لینک مخفی
    if has_hidden_link(msg):
        return True

    # لینک دکمه‌ها
    if has_button_link(msg):
        return True

    # لینک مستقیم
    if LINK_PATTERN.search(text):
        return True

    # دامنه
    if DOMAIN_PATTERN.search(text):
        return True

    return False


# ==========================================
# AD FILTER
# ==========================================

def is_ad(text):

    if not text:
        return False

    return any(
        keyword.lower() in text.lower()
        for keyword in AD_KEYWORDS
    )


# ==========================================
# NEWS FILTER
# ==========================================

def is_relevant(text):

    if not text:
        return False

    if is_ad(text):
        return False

    keywords = WAR_KEYWORDS + SCHOOL_KEYWORDS

    return any(
        keyword in text
        for keyword in keywords
    )


# ==========================================
# CLEAN TEXT
# ==========================================


SOURCE_FOOTER_PATTERN = re.compile(
    r"اخبار\s*روز\s*ایران\s*🗓?\s*\|?",
    re.IGNORECASE
)

def clean_text(text):
    if not text:
        return ""

    # حذف امضای کانال مبدأ
    text = SOURCE_FOOTER_PATTERN.sub("", text)

    # حذف آیدی کانال‌های مبدأ
    text = MENTION_PATTERN.sub("", text)

    # حذف هشتگ‌های مبدأ
    text = HASHTAG_PATTERN.sub("", text)

    # مرتب‌سازی فاصله‌ها
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()



# ==========================================
# SUMMARIZER
# ==========================================


def summarize_text(text, max_sentences=2):

    try:
        max_sentences = int(max_sentences)
    except (TypeError, ValueError):
        max_sentences = 2

    max_sentences = max(1, max_sentences)

    if not text or len(text.strip()) < 50:
        return text

    sentences = re.split(r"[.!?؟۔\n]+", text)

    sentences = [
        s.strip()
        for s in sentences
        if len(s.strip()) > 10
    ]

    if len(sentences) <= max_sentences:
        return text

    words = re.findall(r"\w+", text.lower())
    frequency = Counter(words)

    scored = []

    for index, sentence in enumerate(sentences):

        sentence_words = re.findall(
            r"\w+",
            sentence.lower()
        )

        score = sum(
            frequency.get(word, 0)
            for word in sentence_words
        )

        scored.append((score, index, sentence))

    best = sorted(
        scored,
        key=lambda item: item[0],
        reverse=True
    )[:max_sentences]

    selected = {item[1] for item in best}

    result = [
        sentence
        for index, sentence in enumerate(sentences)
        if index in selected
    ]

    return ". ".join(result) + "."


# ==========================================
# PROCESS TEXT
# ==========================================

def process_text(text, max_sentences=2):
    if not text:
        return ""

    # حذف امضای کانال مقصد از پیام‌های قبلاً پردازش‌شده
    text = re.sub(
        r"(?im)^[ \t]*•?[ \t]*@iran_news_ET[ \t]*\|[ \t]*#Bot[ \t]*$",
        "",
        text
    )

    # حذف تبلیغات و معرفی کانال‌ها
    ad_patterns = [
        r"(?im)^.*مرجع اصلی اخبار.*$",
        r"(?im)^.*اخبار محرمانه.*$",
        r"(?im)^.*فوق سری.*$",
        r"(?im)^.*مرجع رسمی اخبار جهان.*$",
        r"(?im)^.*انعکاس تی وی.*$",
        r"(?im)^.*برای دیدن واقعیت.*$",
        r"(?im)^.*برای دیدن اخبار.*$",
        r"(?im)^.*رسانه خبری.*$",
        r"(?im)^.*در فضای مجازی.*$",
    ]

    for pattern in ad_patterns:
        text = re.sub(pattern, "", text)

    # حذف آیدی‌ها و هشتگ‌های مبدأ
    text = MENTION_PATTERN.sub("", text)
    text = HASHTAG_PATTERN.sub("", text)

    # پاک‌سازی خطوط خالی و تزئینی
    lines = []
    for line in text.splitlines():
        line = line.strip()

        if not line:
            continue

        if line in ("|", "▫️", "♻️", "🔝","🚨","☑️","👇"):
            continue

        lines.append(line)

    body = "\n".join(lines).strip()

    if not body:
        return ""

    body = summarize_text(body, max_sentences=max_sentences)
    body = re.sub(r"\n{2,}", "\n", body).strip()

    return f"{body}\n\n{TARGET_TAG}"
    
# ==========================================
# MEDIA
# ==========================================

def get_media_extension(msg):

    if getattr(msg, "photo", None):
        return ".jpg"

    file_info = getattr(msg, "file", None)

    if file_info:

        ext = getattr(file_info, "ext", None)

        if ext:
            return ext

        mime = getattr(file_info, "mime_type", None)

        if mime:
            return mimetypes.guess_extension(mime) or ".bin"

    return ".bin"


def get_media_kind(msg):

    file_info = getattr(msg, "file", None)

    mime = getattr(file_info, "mime_type", None) if file_info else None

    ext = get_media_extension(msg).lower()

    if getattr(msg, "photo", None):
        return "PHOTO"

    if mime == "image/gif" or ext == ".gif":
        return "GIF"

    if mime and mime.startswith("video/"):
        return "VIDEO"

    if ext in (".mp4", ".mov", ".webm", ".m4v"):
        return "VIDEO"

    if mime and mime.startswith("image/"):
        return "PHOTO"

    return "MEDIA"


async def download_media(client, msg, channel):

    os.makedirs(TEMP_DIR, exist_ok=True)

    ext = get_media_extension(msg)

    safe_channel = re.sub(
        r"[^a-zA-Z0-9_-]",
        "_",
        channel
    )

    file_path = os.path.join(
        TEMP_DIR,
        f"{safe_channel}_{msg.id}{ext}"
    )

    try:

        downloaded = await client.download_media(
            msg,
            file=file_path
        )

        if downloaded:
            return str(downloaded)

        return None

    except Exception as e:

        log.error(
            "Download failed: %s",
            e
        )

        return None


# ==========================================
# SEND TEXT
# ==========================================

async def send_text(client, text):

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            await client.send_message(
                TARGET_CHANNEL,
                text
            )

            return True

        except Exception as e:

            log.error(
                "Text send attempt %s failed: %s",
                attempt,
                e
            )

            if attempt < MAX_RETRIES:
                await asyncio.sleep(attempt * 5)

    return False


# ==========================================
# SEND MEDIA
# ==========================================

async def send_media(client, file_path, caption, kind="MEDIA"):

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            await client.send_file(
                TARGET_CHANNEL,
                file_path,
                caption=caption or "",
                force_document=False
            )

            log.info("[MEDIA TYPE] %s", kind)
            return True

        except Exception as e:
            log.error(
                "Media send attempt %s failed: %s",
                attempt,
                e
            )

            if attempt < MAX_RETRIES:
                await asyncio.sleep(attempt * 5)

    return False

# ==========================================
# PROCESS MESSAGE
# ==========================================

async def process_message(client, channel, msg):

    original_text = getattr(
        msg,
        "message",
        None
    ) or ""

    # مرحله اول: رد لینک‌های مخفی و مستقیم

    if has_linked_content(msg):

        log.info(
            "[LINK BLOCKED] %s | ID=%s",
            channel,
            msg.id
        )

        return True

    # مرحله دوم: فیلتر خبر

    if not is_relevant(original_text):

        log.info(
            "[IRRELEVANT] %s | ID=%s",
            channel,
            msg.id
        )

        return True

    # مرحله سوم: پاکسازی آیدی‌ها و هشتگ‌ها

    caption = process_text(
        original_text,
        channel
    )

    # مرحله چهارم: ارسال رسانه

    if getattr(msg, "media", None):

        file_path = await download_media(
            client,
            msg,
            channel
        )

        if not file_path:
            log.error("[DOWNLOAD FAILED] ID=%s", msg.id)
            return False

        try:

            kind = get_media_kind(msg)

            success = await send_media(
                    client,
                    file_path,
                    caption,
                    kind=kind
            )

            if success:

                log.info(
                    "[%s SENT] %s | ID=%s",
                    kind,
                    channel,
                    msg.id
                )

            return success

        finally:

            try:
                os.remove(file_path)
            except OSError:
                pass

    # مرحله پنجم: ارسال متن

    if caption:

        success = await send_text(
            client,
            caption
        )

        if success:
            log.info(
                "[TEXT SENT] %s | ID=%s",
                channel,
                msg.id
            )

        return success

    return True


# ==========================================
# CHANNEL PROCESSING
# ==========================================

async def process_channel(client, channel, state):

    last_id = int(state.get(channel, 0))

    log.info(
        "[CHANNEL] %s | LAST ID=%s",
        channel,
        last_id
    )

    peer = await client.get_input_entity(channel)

    result = await client(
        functions.messages.GetHistoryRequest(
            peer=peer,
            limit=MESSAGE_LIMIT,
            offset_id=0,
            offset_date=None,
            add_offset=0,
            max_id=0,
            min_id=0,
            hash=0
        )
    )

    messages = [
        msg for msg in result.messages
        if getattr(msg, "id", 0) > last_id
    ]

    messages.sort(
        key=lambda msg: msg.id
    )

    for msg in messages:

        try:

            success = await process_message(
                client,
                channel,
                msg
            )

            if not success:

                log.error(
                    "[FAILED - WILL RETRY] %s | ID=%s",
                    channel,
                    msg.id
                )

                break

            state[channel] = msg.id

            save_state(state)

            await asyncio.sleep(SEND_DELAY)

        except Exception:

            log.exception(
                "[MESSAGE ERROR] %s | ID=%s",
                channel,
                msg.id
            )

            break


# ==========================================
# MAIN
# ==========================================

async def main():

    print("[START] Eitaa Bot")

    if not SESSION:

        raise RuntimeError(
            "EITAA_SESSION environment variable is missing"
        )

    os.makedirs(
        TEMP_DIR,
        exist_ok=True
    )

    state = load_state()

    client = EitaaClient(
        StringSession(SESSION),
        receive_updates=False
    )

    try:

        print("[CONNECT] Connecting...")

        await client.connect()

        print("[OK] Connected to Eitaa")

        for channel in SOURCE_CHANNELS:

            try:

                await process_channel(
                    client,
                    channel,
                    state
                )

            except Exception:

                log.exception(
                    "[CHANNEL ERROR] %s",
                    channel
                )

            save_state(state)

        print("[DONE] All channels processed")

    finally:

        try:

            await asyncio.wait_for(
                client.disconnect(),
                timeout=10
            )

        except Exception as e:

            log.error(
                "Disconnect error: %s",
                e
            )

        print("[DISCONNECT] Connection closed")


# ==========================================
# RUN
# ==========================================

if __name__ == "__main__":

    try:

        asyncio.run(
            asyncio.wait_for(
                main(),
                timeout=600
            )
        )

    except asyncio.TimeoutError:

        log.error("[TIMEOUT] Execution exceeded 10 minutes")

    except KeyboardInterrupt:

        log.warning("[STOPPED] Bot stopped manually")

    except Exception:

        log.exception("[FATAL] Bot execution failed")
        raise
