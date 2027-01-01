import asyncio
import importlib.metadata
import json
import os
import re
import subprocess
import sys
from pathlib import Path


def update_eitaa_library():
    """Update eitaax before importing pyeitaa, so the new code is loaded."""
    package_name = "eitaax"
    try:
        try:
            old_version = importlib.metadata.version(package_name)
        except importlib.metadata.PackageNotFoundError:
            old_version = None

        print("[UPDATE] بررسی نسخه کتابخانه ایتا...")
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--upgrade", "--no-cache-dir", package_name],
            check=True,
            timeout=240,
        )
        new_version = importlib.metadata.version(package_name)
        if old_version != new_version:
            print(f"[UPDATE] نسخه کتابخانه تغییر کرد: {old_version or 'نصب‌نشده'} -> {new_version}")
        else:
            print(f"[UPDATE] کتابخانه به‌روز است: {new_version}")
    except Exception as exc:
        try:
            installed = importlib.metadata.version(package_name)
        except importlib.metadata.PackageNotFoundError:
            raise RuntimeError("نصب eitaax ناموفق بود و نسخه‌ای از آن روی سیستم وجود ندارد.") from exc
        print(f"[UPDATE] بروزرسانی آنلاین انجام نشد؛ نسخه نصب‌شده {installed} استفاده می‌شود: {exc}")


update_eitaa_library()

from pyeitaa import EitaaClient, StringSession

# ============================================================
# تنظیمات
# ============================================================

# نشست ورود ایتا را مستقیم اینجا قرار بده.
# مقدار قبلی که در گفتگو فرستاده شد افشاشده محسوب می‌شود؛ از نشست تازه استفاده کن.
# این‌ها مقادیر پیش‌فرض عمومی کلاینت وب EitaaPy هستند، نه توکن ورود حساب.
API_ID = 1025907
API_HASH = "452b0359b988148995f22ff0f4229750"

# اگر نشست StringSession داری، می‌توانی بار اول اینجا واردش کنی.
# پس از اجرا، نسخه تازه نشست به‌طور خودکار در eitaa_session.txt ذخیره می‌شود.
# اگر خالی بماند، کتابخانه ورود تعاملی با شماره و کد تأیید را انجام می‌دهد.
SESSION = os.getenv("EITAA_SESSION", "").strip()
SESSION_FILE = Path("eitaa_session.txt")

SOURCE_CHANNELS = [
    "@Squad_iran",
    "@irDefender",
    "@IRAN_DIDEHBAN",
    "@inter_pashmam",
    "@NewsRooz",
]

# آیدی کانال‌هایی که باید از متن پست مبدأ حذف شوند.
# برای حذف آیدی کانال جدید، آن را به این فهرست اضافه کن.
REMOVE_CHANNEL_IDS = SOURCE_CHANNELS + ["@akharinkhabar"]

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


def remove_source_channel_ids(text):
    """آیدی کانال‌های مبدأ را از متن حذف می‌کند؛ تگ مقصد بعداً اضافه می‌شود."""
    if not text:
        return ""

    # فقط آیدی‌هایی حذف می‌شوند که در REMOVE_CHANNEL_IDS تعریف شده‌اند.
    # این کار از حذف اشتباهی آیدی افراد یا کانال‌های دیگری که در خبر ذکر شده‌اند جلوگیری می‌کند.
    escaped_ids = [re.escape(item.lstrip("@")) for item in REMOVE_CHANNEL_IDS if item]
    if not escaped_ids:
        return text

    pattern = re.compile(
        r"(?<![A-Za-z0-9_])@(?:" + "|".join(escaped_ids) + r")(?![A-Za-z0-9_])",
        re.IGNORECASE,
    )

    cleaned_lines = []
    for line in text.splitlines():
        # خطوط انتساب/امضای کانال مبدأ را یک‌جا حذف کن؛
        # مثلاً: - @Inter_PaShmam | #160
        # این کار مانع باقی‌ماندن عدد، خط تیره یا جداکننده پس از حذف هشتگ می‌شود.
        if pattern.search(line):
            continue
        if line.strip():
            cleaned_lines.append(line)

    return "\n".join(cleaned_lines).strip()


def remove_hashtags(text):
    """حذف همه هشتگ‌ها مانند #t و #خبر، حتی اگر به متن چسبیده باشند."""
    if not text:
        return ""

    # هر عبارت از # تا انتهای همان کلمه/بخش بدون فاصله حذف می‌شود.
    # الگو # تنها را هم حذف می‌کند تا علامت اضافه باقی نماند.
    text = re.sub(r"#[^\s#]*", " ", text)

    cleaned_lines = []
    for line in text.splitlines():
        line = re.sub(r"[ \t]{2,}", " ", line).strip()
        # جداکننده‌های باقی‌مانده در ابتدا/انتهای خط را جمع می‌کند.
        line = re.sub(r"^[|•·،,:：\-–—\s]+|[|•·،,:：\-–—\s]+$", "", line)
        if line:
            cleaned_lines.append(line)

    return "\n".join(cleaned_lines).strip()


def process_text(text, max_sentences=2):
    # برای مدیای بدون کپشن، تگ کانال به‌تنهایی کپشن می‌شود.
    if not text or not text.strip():
        return TARGET_TAG

    # حذف شناسه کانال‌های مبدأ و تمام هشتگ‌های متن مبدأ
    text = remove_source_channel_ids(text)
    body = strip_links_and_junk(text.strip())
    body = remove_hashtags(body)
    body = summarize_text(body, max_sentences=max_sentences)

    clean_lines = [line.strip() for line in body.splitlines() if line.strip()]
    body = "\n".join(clean_lines).strip()

    if not body:
        return TARGET_TAG

    return f"{body}\n\n{TARGET_TAG}"


# ============================================================
# دریافت پیام‌های جدید
# ============================================================

async def fetch_new_messages(client, channel, last_id):
    """دریافت پیام‌ها با API سطح‌بالای کتابخانه؛ بدون فراخوانی خام GetHistoryRequest."""
    messages = []

    if last_id <= 0:
        async for msg in client.iter_messages(
            channel,
            limit=INITIAL_MESSAGES,
            reverse=True,
        ):
            if getattr(msg, "id", None) is not None:
                messages.append(msg)

        messages.sort(key=lambda item: int(item.id))
        print(
            f"[HISTORY] {channel}: اجرای اول؛ "
            f"حداکثر {INITIAL_MESSAGES} پیام آخر بررسی می‌شود."
        )
        return messages

    async for msg in client.iter_messages(
        channel,
        min_id=last_id,
        reverse=True,
    ):
        if getattr(msg, "id", None) is not None and int(msg.id) > last_id:
            messages.append(msg)

    # جلوگیری از تکرار احتمالی و اطمینان از ترتیب قدیمی به جدید
    unique = {int(item.id): item for item in messages}
    return [unique[msg_id] for msg_id in sorted(unique)]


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

    new_messages = await fetch_new_messages(client, channel, last_id)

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


def load_session_string():
    """در GitHub Actions نشست از متغیر EITAA_SESSION خوانده می‌شود.
    در اجرای محلی، فایل eitaa_session.txt هم می‌تواند استفاده شود.
    """
    if SESSION:
        print("[SESSION] نشست از تنظیم اجرای برنامه بارگذاری شد.")
        return SESSION

    try:
        if SESSION_FILE.exists():
            saved = SESSION_FILE.read_text(encoding="utf-8").strip()
            if saved:
                print("[SESSION] نشست ذخیره‌شده از فایل بارگذاری شد.")
                return saved
    except OSError as exc:
        print(f"[SESSION] خواندن فایل نشست ناموفق بود: {exc}")

    return ""


def save_session_string(client):
    """ذخیره StringSession پس از تمدید احتمالی توکن داخلی یا تغییرات نشست."""
    try:
        session_value = client.session.save()
        if not isinstance(session_value, str) or not session_value.strip():
            print("[SESSION] خروجی ذخیره نشست معتبر نبود؛ ذخیره انجام نشد.")
            return

        temp_path = SESSION_FILE.with_suffix(SESSION_FILE.suffix + ".tmp")
        temp_path.write_text(session_value, encoding="utf-8")
        os.replace(temp_path, SESSION_FILE)
        print(f"[SESSION] نشست به‌روز ذخیره شد: {SESSION_FILE}")
    except Exception as exc:
        print(f"[SESSION] ذخیره نشست ممکن نشد: {exc}")


# ============================================================
# اجرای اصلی
# ============================================================

async def _main():
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    state = load_state()

    saved_session = load_session_string()
    if not saved_session:
        raise RuntimeError(
            "نشست ورود پیدا نشد. یک‌بار ورود اولیه را روی رایانه محلی انجام بده "
            "و مقدار StringSession را در GitHub Actions با نام EITAA_SESSION تنظیم کن. "
            "در GitHub Actions از client.start() تعاملی استفاده نمی‌شود."
        )

    client = EitaaClient(
        StringSession(saved_session),
        api_id=API_ID,
        api_hash=API_HASH,
        receive_updates=False,
        request_retries=3,
    )

    connected = False
    try:
        print("[START] اتصال با نشست موجود به ایتا...")
        # connect() تعاملی نیست؛ get_me() بلافاصله معتبر بودن نشست را می‌سنجد.
        await client.connect()
        connected = True

        me = await client.get_me()
        account_name = (
            getattr(me, "username", None)
            or getattr(me, "first_name", None)
            or "کاربر"
        )
        print(f"[OK] اتصال و ورود برقرار شد: {account_name}")

        for channel in SOURCE_CHANNELS:
            try:
                await process_channel(client, channel, state)
            except Exception as exc:
                print(f"[ERROR] خطا در کانال {channel}: {exc}")
                save_state(state)

        save_state(state)
        print("[DONE] پردازش همه کانال‌ها تمام شد.")

    finally:
        if connected:
            try:
                await asyncio.wait_for(client.disconnect(), timeout=15)
                print("[DISCONNECT] اتصال بسته شد.")
            except asyncio.TimeoutError:
                print("[DISCONNECT] بستن اتصال بیشتر از ۱۵ ثانیه طول کشید.")
            except Exception as exc:
                print(f"[DISCONNECT] خطا هنگام بستن اتصال: {exc}")

        # این فایل در اجرای محلی ذخیره می‌شود؛ runnerهای GitHub موقت‌اند.
        save_session_string(client)


async def main():
    try:
        await asyncio.wait_for(_main(), timeout=600)
    except asyncio.TimeoutError:
        print("[TIMEOUT] اجرای کل اسکریپت بیشتر از ۱۰ دقیقه طول کشید.")
    except Exception as e:
        import traceback
        print(f"[FATAL] اجرای برنامه متوقف شد: {e}")
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
