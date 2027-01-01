
import asyncio
import json
import os
import re
import logging
import mimetypes

from pathlib import Path
from collections import Counter
from pyeitaa import EitaaClient, StringSession, functions


# ================= CONFIG =================

SESSION = os.getenv("EITAA_SESSION", "")

SOURCE_CHANNELS = [
    "@Squad_iran",
    "@irDefender",
    "@IRAN_DIDEHBAN",
    "@inter_pashmam",
    "@NewsRooz",
]

TARGET_CHANNEL = "@iran_news_ET"
TARGET_TAG = "•@iran_news_ET | #Bot"

STATE_FILE = "state.json"
TEMP_DIR = Path("temp_media")

MESSAGE_LIMIT = 10
SEND_DELAY = 3
MAX_RETRIES = 3

# ================= KEYWORDS =================

WAR_KEYWORDS = [
    "جنگ", "ایران", "آمریکا", "امریکا", "کوبا",
    "نفتکش", "تنگه هرمز", "هرمز", "گاز",
    "رئیس جمهور", "رئیس‌جمهور", "نفت", "ترامپ",
    "اسرائیل", "غزه", "لبنان", "سوریه", "عراق",
    "تحریم", "موشک", "هسته‌ای", "مذاکره",
    "انفجار", "حمله", "ترور", "شهادت", "کشته",
    "مجروح", "سپاه", "ارتش", "پدافند", "راکت",
    "پهپاد", "پهباد", "ناو", "بندر", "یمن",
    "حوثی", "فلسطین", "قدس", "نتانیاهو",
    "پوتین", "روسیه", "چین", "اوکراین", "ناتو",
    "آتش‌بس", "صلح", "جنگنده", "بمب",
    "آتش‌سوزی", "دود", "وزیر دفاع", "فرمانده",
]

SCHOOL_KEYWORDS = [
    "تعطیل", "غیرحضوری", "غیر حضوری", "حضوری",
    "دورکاری", "مدارس", "ادارات", "دانش‌آموزان",
    "آموزش و پرورش", "کلاس", "امتحان", "آزمون",
    "برف", "بارش", "سرما", "مجازی", "انرژی",
    "آلودگی هوا", "دانشگاه", "ترم", "کرمان",
    "تهران", "البرز", "اصفهان", "خوزستان",
]

AD_KEYWORDS = [
    "قرعه‌کشی", "قرعه کشی", "هدیه", "تبلیغات",
    "جایزه", "برنده", "اسکواد", "بازدید",
    "کامنت", "دیدگاه", "ری اکشن", "ری‌اکشن",
    "واکنش", "تعامل", "عملکرد",
]

SHORT_CHANNELS = {
    "@IRAN_DIDEHBAN": 1,
    "@inter_pashmam": 1,
    "@Squad_iran": 2,
    "@irDefender": 2,
    "@NewsRooz": 2,
}

# ================= LOGGING =================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

log = logging.getLogger("EITAA")


# ================= STATE =================

def load_state():
    if not os.path.exists(STATE_FILE):
        return {}

    with open(STATE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_state(state):
    temp = STATE_FILE + ".tmp"

    with open(temp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

    os.replace(temp, STATE_FILE)


# ================= TEXT =================

LINK_PATTERN = re.compile(
    r"https?://\S+|www\.\S+",
    re.IGNORECASE
)

DOMAIN_PATTERN = re.compile(
    r"\b[\w.-]+\.(com|net|org|co|io|me|info|xyz)\b",
    re.IGNORECASE
)

MENTION_PATTERN = re.compile(r"(?<!\w)@[A-Za-z0-9_]+")
HASHTAG_PATTERN = re.compile(r"(?<!\w)#[\w\u0600-\u06FF]+")


def is_ad(text):
    return any(k.lower() in text.lower() for k in AD_KEYWORDS)


def is_relevant(text):
    if not text or is_ad(text):
        return False

    return any(
        k in text
        for k in WAR_KEYWORDS + SCHOOL_KEYWORDS
    )


def clean_text(text):
    if not text:
        return ""

    output = []

    for line in text.splitlines():
        line = line.strip()

        if not line:
            continue

        if LINK_PATTERN.search(line):
            continue

        if DOMAIN_PATTERN.search(line):
            continue

        line = MENTION_PATTERN.sub("", line)
        line = HASHTAG_PATTERN.sub("", line)

        line = re.sub(r"\s+", " ", line).strip()

        if len(line) < 4:
            continue

        if re.fullmatch(r"[\W_]+", line):
            continue

        output.append(line)

    return "\n".join(output)


def summarize_text(text, max_sentences=2):
    if not text or len(text) < 100:
        return text

    sentences = re.split(r"[.!?؟\n]+", text)

    sentences = [
        s.strip() for s in sentences
        if len(s.strip()) > 15
    ]

    if len(sentences) <= max_sentences:
        return text

    frequencies = Counter(
        re.findall(r"\w+", text.lower())
    )

    scored = []

    for index, sentence in enumerate(sentences):
        words = re.findall(r"\w+", sentence.lower())

        score = sum(
            frequencies.get(w, 0)
            for w in words
        )

        scored.append((score, index, sentence))

    best = sorted(
        scored,
        reverse=True
    )[:max_sentences]

    indexes = {item[1] for item in best}

    return ". ".join(
        s for i, s in enumerate(sentences)
        if i in indexes
    ) + "."


def process_text(text, channel):
    body = clean_text(text)

    if not body:
        return ""

    body = summarize_text(
        body,
        SHORT_CHANNELS.get(channel, 2)
    )

    if not body.strip():
        return ""

    return body.strip() + "\n\n" + TARGET_TAG


# ================= MEDIA TYPE =================

def get_media_extension(msg):
    """
    تشخیص پسوند اصلی رسانه برای جلوگیری از ارسال
    عکس و فیلم به شکل فایل بدون نوع.
    """

    file_info = getattr(msg, "file", None)

    ext = getattr(file_info, "ext", None)
    mime = getattr(file_info, "mime_type", None)

    name = getattr(file_info, "name", None)

    if name:
        name_ext = Path(name).suffix.lower()
        if name_ext:
            ext = name_ext

    if ext:
        ext = ext.lower()

    if getattr(msg, "photo", None):
        return ".jpg"

    if ext in [".gif"]:
        return ".gif"

    if mime == "image/gif":
        return ".gif"

    if mime and mime.startswith("image/"):
        return mimetypes.guess_extension(mime) or ".jpg"

    if mime and mime.startswith("video/"):
        return mimetypes.guess_extension(mime) or ".mp4"

    if ext:
        return ext

    return ".bin"


def get_media_kind(msg, ext):
    file_info = getattr(msg, "file", None)
    mime = getattr(file_info, "mime_type", None)

    if ext == ".gif" or mime == "image/gif":
        return "GIF"

    if getattr(msg, "photo", None):
        return "PHOTO"

    if mime and mime.startswith("image/"):
        return "PHOTO"

    if mime and mime.startswith("video/"):
        return "VIDEO"

    if ext in [".mp4", ".mov", ".m4v", ".webm"]:
        return "VIDEO"

    return "FILE"


# ================= DOWNLOAD MEDIA =================

async def download_media(client, msg, channel):

    TEMP_DIR.mkdir(exist_ok=True)

    ext = get_media_extension(msg)

    safe_channel = re.sub(
        r"[^a-zA-Z0-9_-]",
        "_",
        channel
    )

    path = TEMP_DIR / f"{safe_channel}_{msg.id}{ext}"

    try:
        downloaded = await client.download_media(
            msg,
            file=str(path)
        )

        if downloaded:
            return str(downloaded)

        return None

    except Exception as e:
        log.error("Download error: %s", e)
        return None


# ================= SEND MEDIA =================

async def send_media(client, file_path, caption, kind):

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            # فایل با پسوند صحیح ارسال می‌شود.
            # send_file در این کتابخانه برای رسانه استفاده می‌شود.

            await client.send_file(
                TARGET_CHANNEL,
                file_path,
                caption=caption
            )

            log.info(
                "%s sent successfully: %s",
                kind,
                Path(file_path).name
            )

            return True

        except Exception as e:

            log.warning(
                "Media send attempt %s failed: %s",
                attempt,
                e
            )

            if attempt < MAX_RETRIES:
                await asyncio.sleep(attempt * 5)

    return False


# ================= SEND TEXT =================

async def send_text(client, text):

    if not text:
        return True

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            await client.send_message(
                TARGET_CHANNEL,
                text
            )

            return True

        except Exception as e:

            log.warning(
                "Text send attempt %s failed: %s",
                attempt,
                e
            )

            if attempt < MAX_RETRIES:
                await asyncio.sleep(attempt * 5)

    return False


# ================= PROCESS MESSAGE =================

async def process_message(client, channel, msg):

    original_text = msg.message or ""

    media = bool(getattr(msg, "media", None))

    if not is_relevant(original_text):
        log.info(
            "Skipped irrelevant/ad: %s id=%s",
            channel,
            msg.id
        )
        return True

    caption = process_text(
        original_text,
        channel
    )

    if media:

        downloaded = await download_media(
            client,
            msg,
            channel
        )

        if not downloaded:
            log.error("Media download failed: %s", msg.id)
            return False

        ext = Path(downloaded).suffix.lower()
        kind = get_media_kind(msg, ext)

        try:

            success = await send_media(
                client,
                downloaded,
                caption,
                kind
            )

            return success

        finally:

            try:
                os.remove(downloaded)
            except OSError:
                pass

    return await send_text(
        client,
        caption
    )


# ================= CHANNEL PROCESSOR =================

async def process_channel(client, channel, state):

    last_id = int(state.get(channel, 0))

    log.info(
        "Processing %s | Last ID: %s",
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
        m for m in result.messages
        if getattr(m, "id", 0) > last_id
    ]

    messages.sort(key=lambda m: m.id)

    for msg in messages:

        try:

            success = await process_message(
                client,
                channel,
                msg
            )

            if not success:

                log.error(
                    "Delivery failed; will retry later: %s",
                    msg.id
                )

                break

            state[channel] = msg.id
            save_state(state)

            await asyncio.sleep(SEND_DELAY)

        except Exception as e:

            log.exception(
                "Message error %s: %s",
                msg.id,
                e
            )

            break


# ================= MAIN =================

async def main():

    print("[START] Eitaa News Bot")

    if not SESSION.strip():
        raise RuntimeError("EITAA_SESSION is missing")

    TEMP_DIR.mkdir(exist_ok=True)

    state = load_state()

    client = EitaaClient(
        StringSession(SESSION),
        receive_updates=False
    )

    try:

        print("[CONNECT] Connecting to Eitaa...")

        await client.connect()

        print("[OK] Connected.")

        for channel in SOURCE_CHANNELS:

            try:

                await process_channel(
                    client,
                    channel,
                    state
                )

            except Exception as e:

                log.exception(
                    "Channel error %s: %s",
                    channel,
                    e
                )

            save_state(state)

        print("[DONE] All channels processed.")

    finally:

        try:
            await asyncio.wait_for(
                client.disconnect(),
                timeout=10
            )
        except Exception as e:
            log.warning("Disconnect error: %s", e)

        print("[DISCONNECT] Connection closed.")


if __name__ == "__main__":

    try:
        asyncio.run(
            asyncio.wait_for(main(), timeout=600)
        )

    except asyncio.TimeoutError:
        log.error("Execution timed out.")

    except Exception:
        log.exception("Fatal error")
        raise
