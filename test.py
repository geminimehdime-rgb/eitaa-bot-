
import asyncio
import json
import os
import re
import logging
from pathlib import Path
from collections import Counter

from pyeitaa import EitaaClient, StringSession, functions


# ==========================================
# NOVA / TM NEWS BOT - EITAA ONLY
# ==========================================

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

STATE_FILE = Path("state.json")
TEMP_DIR = Path("temp_media")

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


# ==========================================
# LOGGING
# ==========================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

log = logging.getLogger("EitaaNewsBot")


# ==========================================
# STATE
# ==========================================

def load_state():
    if not STATE_FILE.exists():
        return {}

    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception as e:
        log.error("State read error: %s", e)
        raise RuntimeError("state.json is unreadable; refusing to reset it.")


def save_state(state):
    temp = STATE_FILE.with_suffix(".tmp")

    with open(temp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

    os.replace(temp, STATE_FILE)


# ==========================================
# TEXT CLEANING
# ==========================================

LINK_PATTERN = re.compile(
    r"https?://\S+|www\.\S+",
    re.IGNORECASE
)

DOMAIN_PATTERN = re.compile(
    r"\b[\w.-]+\.(?:com|net|org|co|io|me|info|xyz)\b",
    re.IGNORECASE
)

HASHTAG_PATTERN = re.compile(r"(?<!\w)#[\w\u0600-\u06FF]+")

MENTION_PATTERN = re.compile(r"(?<!\w)@[A-Za-z0-9_]+")


def is_ad(text):
    text = (text or "").lower()
    return any(word.lower() in text for word in AD_KEYWORDS)


def is_relevant(text):
    if not text or is_ad(text):
        return False

    keywords = WAR_KEYWORDS + SCHOOL_KEYWORDS

    return any(word in text for word in keywords)


def clean_text(text):
    if not text:
        return ""

    lines = []

    for line in text.splitlines():

        line = line.strip()

        if not line:
            continue

        if LINK_PATTERN.search(line):
            continue

        if DOMAIN_PATTERN.search(line):
            continue

        # Remove channel IDs and mentions
        line = MENTION_PATTERN.sub("", line)

        # Remove hashtags including #t
        line = HASHTAG_PATTERN.sub("", line)

        line = re.sub(r"\s+", " ", line).strip()

        if len(line) < 4:
            continue

        if re.fullmatch(r"[\W_]+", line):
            continue

        lines.append(line)

    return "\n".join(lines).strip()


# ==========================================
# SIMPLE TEXT SUMMARIZER
# ==========================================

def summarize_text(text, max_sentences=2):

    if not text or len(text) < 100:
        return text

    sentences = re.split(r"[.!?؟\n]+", text)

    sentences = [
        s.strip()
        for s in sentences
        if len(s.strip()) > 15
    ]

    if len(sentences) <= max_sentences:
        return text

    words = re.findall(r"\w+", text.lower())

    frequencies = Counter(words)

    scored = []

    for index, sentence in enumerate(sentences):

        sentence_words = re.findall(
            r"\w+",
            sentence.lower()
        )

        score = sum(
            frequencies.get(word, 0)
            for word in sentence_words
        )

        scored.append((score, index, sentence))

    best = sorted(
        scored,
        key=lambda x: x[0],
        reverse=True
    )[:max_sentences]

    best_indices = {item[1] for item in best}

    result = [
        sentence
        for index, sentence in enumerate(sentences)
        if index in best_indices
    ]

    return ". ".join(result) + "."


def process_text(text, channel):

    body = clean_text(text)

    if not body:
        return ""

    max_sentences = SHORT_CHANNELS.get(channel, 2)

    body = summarize_text(
        body,
        max_sentences=max_sentences
    )

    body = body.strip()

    if not body:
        return ""

    return f"{body}\n\n{TARGET_TAG}"


# ==========================================
# MEDIA
# ==========================================

async def download_media(client, msg, channel):

    TEMP_DIR.mkdir(exist_ok=True)

    safe_channel = re.sub(
        r"[^a-zA-Z0-9_-]",
        "_",
        channel
    )

    file_path = TEMP_DIR / f"{safe_channel}_{msg.id}"

    try:
        downloaded = await client.download_media(
            msg,
            file=str(file_path)
        )

        if downloaded:
            return str(downloaded)

        return None

    except Exception as e:
        log.error(
            "Download failed %s id=%s: %s",
            channel,
            msg.id,
            e
        )

        return None


async def send_media_with_retry(
    client,
    channel,
    file_path,
    caption
):

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            await client.send_file(
                channel,
                file_path,
                caption=caption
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


async def send_text_with_retry(
    client,
    channel,
    text
):

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            await client.send_message(
                channel,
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


# ==========================================
# MESSAGE PROCESSING
# ==========================================

async def process_message(
    client,
    channel,
    msg
):

    original_text = msg.message or ""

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

    # Media may contain useful visual information
    # even when its caption is empty.
    if msg.media:

        downloaded = await download_media(
            client,
            msg,
            channel
        )

        if downloaded:

            try:

                sent = await send_media_with_retry(
                    client,
                    TARGET_CHANNEL,
                    downloaded,
                    caption
                )

                if sent:
                    log.info(
                        "Media sent: %s id=%s",
                        channel,
                        msg.id
                    )

                    return True

                log.error(
                    "Media delivery failed: %s id=%s",
                    channel,
                    msg.id
                )

                return False

            finally:

                try:
                    os.remove(downloaded)
                except OSError:
                    pass

        log.warning(
            "Media download failed; trying text fallback."
        )

        if caption:
            return await send_text_with_retry(
                client,
                TARGET_CHANNEL,
                caption
            )

        return False

    if caption:

        return await send_text_with_retry(
            client,
            TARGET_CHANNEL,
            caption
        )

    return True


# ==========================================
# CHANNEL PROCESSING
# ==========================================

async def process_channel(client, channel, state):

    log.info("Processing %s", channel)

    last_id = int(state.get(channel, 0))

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
        msg
        for msg in result.messages
        if getattr(msg, "id", 0) > last_id
    ]

    messages.sort(key=lambda m: m.id)

    if not messages:
        log.info("No new messages: %s", channel)
        return

    for msg in messages:

        try:

            success = await process_message(
                client,
                channel,
                msg
            )

            if not success:

                log.error(
                    "Stopping channel to retry later: %s id=%s",
                    channel,
                    msg.id
                )

                break

            state[channel] = msg.id

            save_state(state)

            await asyncio.sleep(SEND_DELAY)

        except Exception as e:

            log.error(
                "Message processing error %s id=%s: %s",
                channel,
                msg.id,
                e
            )

            # Do not advance the state after an error.
            break


# ==========================================
# MAIN
# ==========================================

async def main():

    print("=" * 45)
    print("       EITAA NEWS BOT")
    print("=" * 45)

    if not SESSION.strip():
        raise RuntimeError(
            "EITAA_SESSION is not configured."
        )

    TEMP_DIR.mkdir(exist_ok=True)

    state = load_state()

    client = EitaaClient(
        StringSession(SESSION),
        receive_updates=False
    )

    try:

        log.info("Connecting to Eitaa...")

        await client.connect()

        log.info("Connected successfully.")

        try:

            state["session"] = client.session.save()
            save_state(state)

        except Exception as e:

            log.warning(
                "Session state update failed: %s",
                e
            )

        for channel in SOURCE_CHANNELS:

            try:

                await process_channel(
                    client,
                    channel,
                    state
                )

            except Exception as e:

                log.error(
                    "Channel error %s: %s",
                    channel,
                    e
                )

            save_state(state)

        log.info("All channels processed.")

    finally:

        try:

            await asyncio.wait_for(
                client.disconnect(),
                timeout=10
            )

        except Exception as e:

            log.warning(
                "Disconnect issue: %s",
                e
            )

        log.info("Connection closed.")


if __name__ == "__main__":

    try:

        asyncio.run(
            asyncio.wait_for(
                main(),
                timeout=600
            )
        )

    except asyncio.TimeoutError:

        log.error("Execution timed out.")

    except KeyboardInterrupt:

        log.warning("Stopped by user.")

    except Exception:

        log.exception("Fatal execution error.")
        raise
