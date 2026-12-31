import asyncio
import json
import os
import re
from pathlib import Path

from pyeitaa import EitaaClient, StringSession, functions

# ============================================================
# تنظیمات
# ============================================================

# نشست ورود ایتا را مستقیم اینجا قرار بده.
# مقدار قبلی که در گفتگو فرستاده شد افشاشده محسوب می‌شود؛ از نشست تازه استفاده کن.
SESSION = "1eyJ0IjogIjQ1MjYuYzlhY2UwNjZmZi4xYjcyNzk2XzU0MTY1MDYyIiwgImkiOiAiNjE2NDYzbXliZjg5c3MxX193ZWIifQ=="

SOURCE_CHANNELS = [
    "@Squad_iran",
    "@irDefender",
    "@IRAN_DIDEHBAN",
    "@inter_pashmam",
    "@NewsRooz",
]

TARGET_CHANNEL = "@iran_news_ET"
TARGET_TAG = "•@iran_news_ET |#Bot"

STATE_FILE = Path("state.json")
TEMP_DIR = Path("temp_media")

HISTORY_PAGE_SIZE = 100
INITIAL_MESSAGES = 5  # در اولین اجرا فقط ۵ پیام آخر هر کانال بررسی می‌شود.
SEND_DELAY_SECONDS = 3
MAX_SEND_RETRIES = 3

LINK_PATTERN = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
DOMAIN_PATTERN = re.compile(
    r"\b[\w.-]+\.(com|net|org|co|io|me|info|xyz)\b",
    re.IGNORECASE,
)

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


# ============================================================
# ذخیره وضعیت
# ============================================================

def load_state():
    if not STATE_FILE.exists():
        return {}

    try:
        with STATE_FILE.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            print("[STATE] ساختار state.json معتبر نیست؛ وضعیت تازه ساخته می‌شود.")
            return {}
        # نسخه قدیمی کد، نشست ورود را هم داخل state.json ذخیره می‌کرد.
        # نشست دیگر در فایل وضعیت نگهداری نمی‌شود.
        data.pop("session", None)
        return data
    except (OSError, json.JSONDecodeError) as e:
        print(f"[STATE] خواندن state.json ناموفق بود: {e}")
        return {}


def save_state(state):
    """ذخیره اتمیک برای جلوگیری از خراب شدن state.json هنگام قطع برنامه."""
    temp_file = STATE_FILE.with_suffix(STATE_FILE.suffix + ".tmp")
    try:
        safe_state = {k: v for k, v in state.items() if k != "session"}
        with temp_file.open("w", encoding="utf-8") as f:
            json.dump(safe_state, f, ensure_ascii=False, indent=2)
        os.replace(temp_file, STATE_FILE)
    except OSError as e:
        print(f"[STATE] خطا در ذخیره وضعیت: {e}")
        try:
            if temp_file.exists():
                temp_file.unlink()
        except OSError:
            pass


def get_last_id(state, channel):
    try:
        return int(state.get(channel, 0))
    except (TypeError, ValueError):
        return 0


# ============================================================
# فیلتر و آماده‌سازی متن
# ============================================================

def is_ad(text):
    if not text:
        return False
    lowered = text.casefold()
    return any(keyword.casefold() in lowered for keyword in AD_KEYWORDS)


def is_relevant(text):
    if not text or is_ad(text):
        return False

    lowered = text.casefold()
    return (
        any(keyword.casefold() in lowered for keyword in WAR_KEYWORDS)
        or any(keyword.casefold() in lowered for keyword in AKHBARAPKH_KEYWORDS)
    )


def is_eligible_message(msg):
    """متن مرتبط یا پیام مدیای بدون کپشن را قابل ارسال می‌داند."""
    text = getattr(msg, "message", None) or ""

    if text.strip():
        return is_relevant(text)

    # عکس/ویدئوی بدون کپشن قبلاً به دلیل متن خالی رد می‌شد.
    return bool(getattr(msg, "media", None))


def summarize_text(text, max_sentences=2):
    if not text or len(text.strip()) < 50:
        return text

    sentences = re.split(r"[.!?؟۔\n]+", text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 10]

    if len(sentences) <= max_sentences:
        return text

    words = re.findall(r"\w+", text)
    frequency = {}
    for word in words:
        frequency[word] = frequency.get(word, 0) + 1

    scored = []
    for sentence in sentences:
        score = sum(
            frequency.get(word, 0)
            for word in re.findall(r"\w+", sentence)
        )
        scored.append((score, sentence))

    scored.sort(reverse=True)
    selected = {sentence for _, sentence in scored[:max_sentences]}
    result = [sentence for sentence in sentences if sentence in selected]
    return ". ".join(result) + "."


def strip_links_and_junk(body):
    clean_lines = []

    for line in body.splitlines():
        value = line.strip()
        if not value:
            continue
        if LINK_PATTERN.search(value):
            continue
        if DOMAIN_PATTERN.search(value):
            continue
        if re.fullmatch(r"[\W_]+", value):
            continue
        if len(value) < 4:
            continue
        clean_lines.append(value)

    result = "\n".join(clean_lines)
    result = DOMAIN_PATTERN.sub("", result)
    return result.strip()


def process_text(text, max_sentences=2):
    # برای مدیای بدون کپشن، تگ کانال به‌تنهایی کپشن می‌شود.
    if not text or not text.strip():
        return TARGET_TAG

    body = strip_links_and_junk(text.strip())
    body = re.sub(r"#[^\s#]+", "", body)
    body = summarize_text(body, max_sentences=max_sentences)

    clean_lines = [line.strip() for line in body.splitlines() if line.strip()]
    body = "\n".join(clean_lines).strip()

    if not body:
        return TARGET_TAG

    return f"{body}\n\n{TARGET_TAG}"


# ============================================================
# دریافت پیام‌های جدید
# ============================================================

async def fetch_new_messages(client, peer, last_id, channel):
    """پیام‌های جدید را صفحه‌بندی می‌کند تا پیام‌های قدیمی‌تر جا نمانند."""
    if last_id <= 0:
        # اولین اجرا: فقط ۵ پیام آخر؛ تاریخچه کامل کانال ناگهان ارسال نمی‌شود.
        result = await client(functions.messages.GetHistoryRequest(
            peer=peer,
            limit=INITIAL_MESSAGES,
            offset_id=0,
            offset_date=None,
            add_offset=0,
            max_id=0,
            min_id=0,
            hash=0,
        ))
        messages = [
            msg for msg in getattr(result, "messages", [])
            if getattr(msg, "id", None) is not None
        ]
        messages.sort(key=lambda msg: msg.id)
        print(
            f"[HISTORY] {channel}: اجرای اول؛ "
            f"حداکثر {INITIAL_MESSAGES} پیام آخر بررسی می‌شود."
        )
        return messages

    collected = {}
    seen_ids = set()
    offset_id = 0

    while True:
        result = await client(functions.messages.GetHistoryRequest(
            peer=peer,
            limit=HISTORY_PAGE_SIZE,
            offset_id=offset_id,
            offset_date=None,
            add_offset=0,
            max_id=0,
            min_id=0,
            hash=0,
        ))

        batch = [
            msg for msg in getattr(result, "messages", [])
            if getattr(msg, "id", None) is not None
        ]
        if not batch:
            break

        page_ids = {int(msg.id) for msg in batch}
        fresh_ids = page_ids - seen_ids
        if not fresh_ids:
            # جلوگیری از حلقه بی‌نهایت در صورت رفتار غیرمنتظره سرور.
            break
        seen_ids.update(fresh_ids)

        for msg in batch:
            if int(msg.id) > last_id:
                collected[int(msg.id)] = msg

        oldest_id = min(page_ids)
        if oldest_id <= last_id:
            break
        if len(batch) < HISTORY_PAGE_SIZE:
            break

        # offset_id صفحه بعد را به سمت پیام‌های قدیمی‌تر می‌برد.
        offset_id = oldest_id

    return [collected[msg_id] for msg_id in sorted(collected)]


# ============================================================
# ارسال مدیا با تلاش مجدد
# ============================================================

async def send_media_with_retry(
    client,
    channel,
    file_path,
    caption,
    max_retries=MAX_SEND_RETRIES,
):
    retry_markers = (
        "RETRY_LIMIT", "523", "timeout", "timed out",
        "connection", "network", "temporarily", "server",
    )

    for attempt in range(1, max_retries + 1):
        try:
            await client.send_file(channel, str(file_path), caption=caption)
            return True
        except Exception as e:
            error_text = str(e)
            retryable = (
                isinstance(e, (TimeoutError, ConnectionError, OSError))
                or any(marker in error_text.casefold() for marker in retry_markers)
            )

            if not retryable or attempt == max_retries:
                print(
                    f"[MEDIA] ارسال ناموفق بود "
                    f"({attempt}/{max_retries}): {e}"
                )
                return False

            wait_seconds = 5 * attempt
            print(
                f"[MEDIA] خطای موقت در ارسال "
                f"({attempt}/{max_retries})؛ "
                f"{wait_seconds} ثانیه صبر می‌کنم: {e}"
            )
            await asyncio.sleep(wait_seconds)

    return False


async def download_message_media(client, msg, channel):
    """مدیا را در پوشه جداگانه هر کانال دانلود می‌کند و پسوند را دست‌کاری نمی‌کند."""
    safe_channel = re.sub(r"[^A-Za-z0-9_-]+", "_", channel).strip("_")
    channel_dir = TEMP_DIR / safe_channel
    channel_dir.mkdir(parents=True, exist_ok=True)

    # به‌جای تحمیل پسوند jpg، خود کتابخانه نام و پسوند مناسب را تعیین می‌کند.
    downloaded = await client.download_media(msg, file=str(channel_dir) + os.sep)
    if not downloaded:
        raise RuntimeError("download_media خروجی معتبری برنگرداند.")

    try:
        downloaded_path = Path(os.fspath(downloaded))
    except TypeError as e:
        raise RuntimeError(
            f"نوع خروجی download_media قابل استفاده نیست: {type(downloaded).__name__}"
        ) from e

    if not downloaded_path.is_file():
        raise FileNotFoundError(
            f"فایل دانلودشده پیدا نشد یا فایل نیست: {downloaded_path}"
        )

    file_size = downloaded_path.stat().st_size
    if file_size <= 0:
        raise RuntimeError(f"فایل دانلودشده خالی است: {downloaded_path}")

    print(
        f"[MEDIA] دانلود شد: {downloaded_path} "
        f"({file_size:,} bytes)"
    )
    return downloaded_path


# ============================================================
# پردازش هر کانال
# ============================================================

async def process_channel(client, channel, state):
    last_id = get_last_id(state, channel)
    print(f"\n[CHANNEL] پردازش {channel} | آخرین شناسه: {last_id}")

    peer = await client.get_input_entity(channel)
    new_messages = await fetch_new_messages(client, peer, last_id, channel)

    if not new_messages:
        print(f"[CHANNEL] پیام جدیدی در {channel} نیست.")
        return

    print(f"[CHANNEL] تعداد پیام‌های جدید پیدا شده: {len(new_messages)}")

    for msg in new_messages:
        msg_id = int(msg.id)
        text = getattr(msg, "message", None) or ""
        has_media = bool(getattr(msg, "media", None))

        if not is_eligible_message(msg):
            state[channel] = msg_id
            save_state(state)
            print(f"[SKIP] پیام غیرمرتبط/تبلیغاتی رد شد: {channel} | id={msg_id}")
            continue

        max_sentences = SHORT_CHANNELS.get(channel, 2)
        new_caption = process_text(text, max_sentences=max_sentences)

        downloaded_path = None

        try:
            if has_media:
                print(f"[MEDIA] شروع دانلود مدیا: {channel} | id={msg_id}")
                downloaded_path = await download_message_media(
                    client, msg, channel
                )

                sent = await send_media_with_retry(
                    client,
                    TARGET_CHANNEL,
                    downloaded_path,
                    new_caption,
                )

                if not sent:
                    # متن تنها ارسال نمی‌شود؛ چون هدف، انتقال خود عکس/مدیاست.
                    raise RuntimeError("ارسال مدیا پس از تلاش مجدد ناموفق بود.")

                print(f"[SENT] مدیا با موفقیت ارسال شد: {channel} | id={msg_id}")

            else:
                await client.send_message(TARGET_CHANNEL, new_caption)
                print(f"[SENT] متن با موفقیت ارسال شد: {channel} | id={msg_id}")

            # فقط پس از ارسال موفق، شناسه پیام ذخیره می‌شود.
            state[channel] = msg_id
            save_state(state)
            await asyncio.sleep(SEND_DELAY_SECONDS)

        except Exception as e:
            print(
                f"[ERROR] پردازش پیام ناموفق بود: "
                f"{channel} | id={msg_id} | {e}"
            )
            # شناسه پیام ناموفق جلو برده نمی‌شود؛ اجرای بعدی دوباره تلاش می‌کند.
            save_state(state)
            break

        finally:
            if downloaded_path is not None:
                try:
                    downloaded_path.unlink(missing_ok=True)
                except OSError as e:
                    print(f"[MEDIA] حذف فایل موقت ناموفق بود: {e}")


# ============================================================
# اجرای اصلی
# ============================================================

async def _main():
    session_str = SESSION.strip()
    if not session_str or session_str == "اینجا_نشست_جدید_ایتا_را_وارد_کن":
        raise RuntimeError(
            "مقدار SESSION را در ابتدای فایل با نشست جدید ایتا جایگزین کن."
        )

    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    state = load_state()

    # نشست در state.json ذخیره نمی‌شود.
    client = EitaaClient(
        StringSession(session_str),
        receive_updates=False,
    )

    connected = False
    try:
        print("[START] اتصال به ایتا...")
        await client.connect()
        connected = True
        print("[OK] اتصال برقرار شد.")

        for channel in SOURCE_CHANNELS:
            try:
                await process_channel(client, channel, state)
            except Exception as e:
                print(f"[ERROR] خطا در کانال {channel}: {e}")
                save_state(state)

        save_state(state)
        print("[DONE] پردازش همه کانال‌ها تمام شد.")

    finally:
        if connected:
            try:
                await asyncio.wait_for(client.disconnect(), timeout=10)
                print("[DISCONNECT] اتصال بسته شد.")
            except asyncio.TimeoutError:
                print("[DISCONNECT] بستن اتصال بیشتر از ۱۰ ثانیه طول کشید.")
            except Exception as e:
                print(f"[DISCONNECT] خطا هنگام بستن اتصال: {e}")


async def main():
    try:
        await asyncio.wait_for(_main(), timeout=600)
    except asyncio.TimeoutError:
        print("[TIMEOUT] اجرای کل اسکریپت بیشتر از ۱۰ دقیقه طول کشید.")
    except Exception as e:
        print(f"[FATAL] اجرای برنامه متوقف شد: {e}")


if __name__ == "__main__":
    asyncio.run(main())
