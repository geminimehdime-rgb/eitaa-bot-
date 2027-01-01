import asyncio
import hashlib
import json
import os
import re
import logging
import mimetypes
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
    "@AkhbareFori",
    "@rasadmilitary",
]

TARGET_CHANNEL = "@iran_news_ET"
TARGET_TAG = "•@iran_news_ET | #Bot"

STATE_FILE = "state.json"
SENT_HASHES_FILE = "sent_hashes.json"
TEMP_DIR = "temp_media"

MESSAGE_LIMIT = 10
SEND_DELAY = 3
MAX_RETRIES = 3

# حداکثر تعداد هش‌های نگهداری‌شده برای جلوگیری از بزرگ‌شدن نامحدود فایل
MAX_SAVED_HASHES = 20000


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

MENTION_PATTERN = re.compile(r"(?<![\w])@[A-Za-z0-9_]{3,}")
HASHTAG_PATTERN = re.compile(r"(?<!\w)#[\w\u0600-\u06FF]+")

SOURCE_PROMO_PATTERNS = [
    r"(?im)^.*مرجع اصلی اخبار.*$",
    r"(?im)^.*اخبار محرمانه.*$",
    r"(?im)^.*فوق\s*سری.*$",
    r"(?im)^.*مرجع رسمی اخبار جهان.*$",
    r"(?im)^.*انعکاس تی.?وی.*$",
    r"(?im)^.*برای دیدن واقعیت.*$",
    r"(?im)^.*برای دیدن اخبار.*$",
    r"(?im)^.*رسانه خبری.*$",
    r"(?im)^.*در فضای مجازی.*$",
    r"(?im)^.*اخبار روز ایران\s*🗓?\s*\|?.*$",
]

TARGET_TAG_PATTERN = re.compile(
    r"(?im)^[ \t]*•?[ \t]*@iran_news_ET[ \t]*\|[ \t]*#Bot[ \t]*$"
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
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(temp, STATE_FILE)


def load_sent_hashes():
    if not os.path.exists(SENT_HASHES_FILE):
        return set()

    try:
        with open(SENT_HASHES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)

        if isinstance(data, list):
            return set(str(item) for item in data)

        return set()
    except Exception as e:
        log.error("Sent hashes load error: %s", e)
        return set()


def save_sent_hashes(sent_hashes):
    # مرتب‌سازی برای ذخیره پایدار و محدودکردن حجم فایل
    values = list(sent_hashes)
    if len(values) > MAX_SAVED_HASHES:
        values = values[-MAX_SAVED_HASHES:]

    temp = SENT_HASHES_FILE + ".tmp"
    with open(temp, "w", encoding="utf-8") as f:
        json.dump(values, f, ensure_ascii=False, indent=2)
    os.replace(temp, SENT_HASHES_FILE)


# ==========================================
# HIDDEN LINK DETECTION
# ==========================================

def has_hidden_link(msg):
    for attr in ("entities", "caption_entities"):
        entities = getattr(msg, attr, None) or []

        for entity in entities:
            entity_type = type(entity).__name__.lower()

            if "texturl" in entity_type or "textlink" in entity_type:
                return True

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

    if has_hidden_link(msg):
        return True

    if has_button_link(msg):
        return True

    if LINK_PATTERN.search(text):
        return True

    if DOMAIN_PATTERN.search(text):
        return True

    return False


# ==========================================
# AD FILTER
# ==========================================

def is_ad(text):
    if not text:
        return False

    lowered = text.lower()
    return any(keyword.lower() in lowered for keyword in AD_KEYWORDS)


# ==========================================
# NEWS FILTER
# ==========================================

def is_relevant(text):
    if not text:
        return False

    if is_ad(text):
        return False

    return any(keyword in text for keyword in WAR_KEYWORDS + SCHOOL_KEYWORDS)


# ==========================================
# TEXT CLEANING
# ==========================================

def clean_text(text):
    if not text:
        return ""

    text = TARGET_TAG_PATTERN.sub("", text)

    for pattern in SOURCE_PROMO_PATTERNS:
        text = re.sub(pattern, "", text)

    lines = []

    for line in text.splitlines():
        line = line.strip()

        if not line:
            continue

        line = MENTION_PATTERN.sub("", line)
        line = HASHTAG_PATTERN.sub("", line)
        line = re.sub(r"[ \t]+", " ", line)
        line = line.strip()

        if not line:
            continue

        if re.fullmatch(r"[\W_]+", line):
            continue

        if line in ("|", "▫️", "♻️", "🔝", "🚨", "☑️", "👇"):
            continue

        lines.append(line)

    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ==========================================
# SUMMARIZER
# ==========================================

def summarize_text(text, max_sentences=2):
    try:
        max_sentences = max(1, int(max_sentences))
    except (TypeError, ValueError):
        max_sentences = 2

    if not text or len(text.strip()) < 50:
        return text

    sentences = re.split(r"[.!?؟۔\n]+", text)
    sentences = [
        sentence.strip()
        for sentence in sentences
        if len(sentence.strip()) > 10
    ]

    if len(sentences) <= max_sentences:
        return text

    words = re.findall(r"\w+", text.lower())
    frequency = Counter(words)

    scored = []
    for index, sentence in enumerate(sentences):
        sentence_words = re.findall(r"\w+", sentence.lower())
        score = sum(frequency.get(word, 0) for word in sentence_words)
        scored.append((score, index, sentence))

    best = sorted(
        scored,
        key=lambda item: item[0],
        reverse=True
    )[:max_sentences]

    selected_indexes = {item[1] for item in best}
    result = [
        sentence
        for index, sentence in enumerate(sentences)
        if index in selected_indexes
    ]

    return ". ".join(result) + "."


# ==========================================
# DUPLICATE DETECTION
# ==========================================

def normalize_news(text):
    if not text:
        return ""

    text = clean_text(text)

    # حذف نشانه‌های مقصد و یکسان‌سازی فاصله‌ها
    text = re.sub(r"@iran_news_ET|#Bot", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text)

    # یکسان‌سازی چند نویسه رایج فارسی/عربی
    text = text.replace("ي", "ی").replace("ك", "ک")
    text = text.replace("\u200c", " ")
    text = re.sub(r"\s+", " ", text)

    return text.strip().lower()


def get_news_hash(text):
    normalized = normalize_news(text)

    if not normalized:
        return ""

    return hashlib.sha256(
        normalized.encode("utf-8")
    ).hexdigest()


# ==========================================
# PROCESS TEXT
# ==========================================

def process_text(text, channel):
    if not text:
        return ""

    body = clean_text(text)
    if not body:
        return ""

    max_sentences = SHORT_CHANNELS.get(channel, 2)
    body = summarize_text(body, max_sentences=max_sentences)
    body = re.sub(r"\n{2,}", "\n", body).strip()

    if not body:
        return ""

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
    safe_channel = re.sub(r"[^a-zA-Z0-9_-]", "_", channel)

    file_path = os.path.join(
        TEMP_DIR,
        f"{safe_channel}_{msg.id}{ext}"
    )

    try:
        downloaded = await client.download_media(msg, file=file_path)
        return str(downloaded) if downloaded else None

    except Exception as e:
        log.error("Download failed: %s", e)
        return None


# ==========================================
# SEND TEXT
# ==========================================

async def send_text(client, text):
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            await client.send_message(TARGET_CHANNEL, text)
            return True

        except Exception as e:
            log.error("Text send attempt %s failed: %s", attempt, e)

            if attempt < MAX_RETRIES:
                await asyncio.sleep(attempt * 5)

    return False


# ==========================================
# SEND MEDIA
# ==========================================

async def send_media(client, file_path, caption, kind="MEDIA"):

    for attempt in range(1, MAX_RETRIES + 1):
        try:

            # فقط عکس به‌صورت تصویر ارسال شود، نه فایل
            if kind == "PHOTO":
                await client.send_file(
                    TARGET_CHANNEL,
                    file_path,
                    caption=caption or "",
                    force_document=False
                )

            # ویدئو و GIF هم به‌صورت رسانه ارسال شوند
            elif kind in ("VIDEO", "GIF"):
                await client.send_file(
                    TARGET_CHANNEL,
                    file_path,
                    caption=caption or "",
                    force_document=False
                )

            else:
                log.info("[UNSUPPORTED MEDIA BLOCKED] %s", kind)
                return True

            log.info("[MEDIA SENT] %s", kind)
            return True

        except Exception as e:
            log.error("[MEDIA ERROR] %s", e)

            if attempt < MAX_RETRIES:
                await asyncio.sleep(attempt * 5)

    return False


# ==========================================
# PROCESS MESSAGE
# ==========================================

async def process_message(client, channel, msg, sent_hashes):

    source_name = str(channel).strip().lower().lstrip("@")

    # جلوگیری کامل از ارسال عکس‌های MEDIA NEWS
    if source_name == "media_news_official":
        if (
            getattr(msg, "photo", None)
            or (
                getattr(msg, "file", None)
                and str(getattr(msg.file, "mime_type", "")).startswith("image/")
            )
        ):
            log.info(
                "[MEDIA NEWS PHOTO BLOCKED] ID=%s",
                msg.id
            )
            return True
    # عکس‌های کانال MEDIA_NEWS_OFFICIAL بازنشر نشوند؛ متن پیام همچنان بررسی می‌شود.
    source_name = str(channel).strip().lower().lstrip("@")
    if source_name == "media_news_official" and getattr(msg, "photo", None):
        log.info("[PHOTO BLOCKED] %s | ID=%s", channel, msg.id)
        return True

    original_text = getattr(msg, "message", None) or ""

    # پیام بدون متن ممکن است رسانه داشته باشد؛ برای هش از متن خالی استفاده می‌شود.
    news_hash = get_news_hash(original_text)

    # جلوگیری از ارسال متن یکسانی که از هر کانال مبدأ قبلاً ارسال شده است.
    # برای پیام‌های کاملاً بدون متن، هش ساخته نمی‌شود تا رسانه‌های بی‌متن حذف نشوند.
    if news_hash and news_hash in sent_hashes:
        log.info(
            "[DUPLICATE BLOCKED] %s | ID=%s",
            channel,
            msg.id
        )
        return True

    if has_linked_content(msg):
        log.info("[LINK BLOCKED] %s | ID=%s", channel, msg.id)
        return True

    if not is_relevant(original_text):
        log.info("[IRRELEVANT] %s | ID=%s", channel, msg.id)
        return True

    caption = process_text(original_text, channel)

    # ارسال رسانه
    if getattr(msg, "media", None):
        file_path = await download_media(client, msg, channel)

        if not file_path:
            log.error("[DOWNLOAD FAILED] %s | ID=%s", channel, msg.id)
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

                if news_hash:
                    sent_hashes.add(news_hash)
                    save_sent_hashes(sent_hashes)

            return success

        finally:
            try:
                os.remove(file_path)
            except OSError:
                pass

    # ارسال متن
    if caption:
        success = await send_text(client, caption)

        if success:
            log.info("[TEXT SENT] %s | ID=%s", channel, msg.id)

            if news_hash:
                sent_hashes.add(news_hash)
                save_sent_hashes(sent_hashes)

        return success

    return True


# ==========================================
# CHANNEL PROCESSING
# ==========================================

async def process_channel(client, channel, state, sent_hashes):
    last_id = int(state.get(channel, 0))

    log.info("[CHANNEL] %s | LAST ID=%s", channel, last_id)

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

    messages.sort(key=lambda msg: msg.id)

    for msg in messages:
        try:
            success = await process_message(
                client,
                channel,
                msg,
                sent_hashes
            )

            if not success:
                log.error(
                    "[FAILED - WILL RETRY] %s | ID=%s",
                    channel,
                    msg.id
                )
                break

            # حتی پیام‌های نامرتبط یا تکراری هم از نظر شناسه پردازش‌شده‌اند.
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

    os.makedirs(TEMP_DIR, exist_ok=True)

    state = load_state()
    sent_hashes = load_sent_hashes()

    log.info("[DEDUP] Loaded %s saved hashes", len(sent_hashes))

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
                    state,
                    sent_hashes
                )

            except Exception:
                log.exception("[CHANNEL ERROR] %s", channel)

            save_state(state)

        print("[DONE] All channels processed")

    finally:
        try:
            await asyncio.wait_for(
                client.disconnect(),
                timeout=10
            )

        except Exception as e:
            log.error("Disconnect error: %s", e)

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
