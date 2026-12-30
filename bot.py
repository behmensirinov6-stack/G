import os
import json
import asyncio
import logging
import hashlib

from TikTokLive import TikTokLiveClient
from TikTokLive.events import EnvelopeEvent

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes
)

# =====================
# LOG SİSTEMİ
# =====================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

log = logging.getLogger("SANDIK_BOT")

# =====================
# ENVIRONMENT AYARLARI
# =====================

BOT_TOKEN = os.getenv("BOT_TOKEN")
EULER_API_KEY = os.getenv("EULER_API_KEY")

ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
FREE_GROUP_ID = int(os.getenv("FREE_GROUP_ID", "0"))
VIP_GROUP_ID = int(os.getenv("VIP_GROUP_ID", "0"))

MAX_LIVES = int(os.getenv("MAX_LIVES", "25"))
VIP_MIN_COINS = int(os.getenv("VIP_MIN_COINS", "50"))

DATA_FILE = "data.json"

# =====================
# MƏLUMAT BAZASI
# =====================

def load_data():
    if not os.path.exists(DATA_FILE):
        return {
            "accounts": [],
            "total_boxes": 0
        }

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {
            "accounts": [],
            "total_boxes": 0
        }


def save_data():
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(
            data,
            f,
            ensure_ascii=False,
            indent=4
        )


data = load_data()

active_lives = {}
seen_boxes = set()
scanner_enabled = True

# =====================
# ADMIN YOXLAMASI
# =====================

def is_admin(update: Update):
    return update.effective_user.id == ADMIN_ID


async def admin_only(update: Update):
    if not is_admin(update):
        await update.message.reply_text(
            "❌ Bu əmr yalnız admin üçündür."
        )
        return False

    return True

# =====================
# START
# =====================

async def start(update, context):

    if not await admin_only(update):
        return

    await update.message.reply_text(
        "🎁 SANDIQ BOTU AKTİVDİR\n\n"
        "👑 ADMIN PANELİ\n\n"
        "/addlive username - Hesab əlavə et\n"
        "/removelive username - Hesabı sil\n"
        "/lives - Hesablar\n"
        "/stats - Statistika\n"
        "/startscan - Axtarışı başlat\n"
        "/stopscan - Axtarışı dayandır\n"
        "/id - Qrup ID\n"
        "/help - Kömək"
    )

# =====================
# HESAB ƏLAVƏ ET
# =====================

async def add_live(update, context):

    if not await admin_only(update):
        return

    if not context.args:
        await update.message.reply_text(
            "İstifadə:\n/addlive username"
        )
        return

    username = context.args[0].replace("@", "").strip()

    if not username.replace("_", "").replace(".", "").isalnum():
        await update.message.reply_text(
            "❌ İstifadəçi adı düzgün deyil."
        )
        return

    if username in data["accounts"]:
        await update.message.reply_text(
            "⚠️ Bu hesab artıq əlavə edilib."
        )
        return

    data["accounts"].append(username)
    save_data()

    await update.message.reply_text(
        f"✅ @{username} əlavə edildi."
    )

# =====================
# HESABI SİL
# =====================

async def remove_live(update, context):

    if not await admin_only(update):
        return

    if not context.args:
        await update.message.reply_text(
            "İstifadə:\n/removelive username"
        )
        return

    username = context.args[0].replace("@", "")

    if username not in data["accounts"]:
        await update.message.reply_text(
            "❌ Hesab tapılmadı."
        )
        return

    data["accounts"].remove(username)
    save_data()

    if username in active_lives:
        active_lives[username].cancel()

    await update.message.reply_text(
        f"🗑 @{username} silindi."
    )

# =====================
# HESABLAR
# =====================

async def lives(update, context):

    if not await admin_only(update):
        return

    if not data["accounts"]:
        await update.message.reply_text(
            "📭 Hesab əlavə edilməyib."
        )
        return

    text = "📋 İZLƏNƏN HESABLAR\n\n"

    for index, username in enumerate(
        data["accounts"], start=1
    ):
        status = (
            "🟢 Bağlantı aktiv"
            if username in active_lives
            else "⚪ Gözləyir"
        )

        text += f"{index}. @{username} — {status}\n"

    await update.message.reply_text(text)

# =====================
# QRUP ID
# =====================

async def group_id(update, context):

    await update.message.reply_text(
        f"🆔 Chat ID:\n{update.effective_chat.id}"
    )

# =====================
# STATİSTİKA
# =====================

async def stats(update, context):

    if not await admin_only(update):
        return

    status = (
        "🟢 Aktiv"
        if scanner_enabled
        else "🔴 Dayandırılıb"
    )

    await update.message.reply_text(
        "📊 BOT STATİSTİKASI\n\n"
        f"📡 Sistem: {status}\n"
        f"👥 Hesablar: {len(data['accounts'])}\n"
        f"🔴 Aktiv bağlantılar: {len(active_lives)}\n"
        f"🎁 Tapılan sandıqlar: {data['total_boxes']}\n"
        f"⭐ VIP minimum: {VIP_MIN_COINS} jeton\n"
        f"📡 Bağlantı limiti: {MAX_LIVES}"
    )

# =====================
# SANDIQ MƏLUMATLARI
# =====================

def event_to_dict(event):

    try:
        from google.protobuf.json_format import MessageToDict

        return MessageToDict(
            event,
            preserving_proto_field_name=True
        )

    except Exception:
        pass

    try:
        return vars(event)
    except Exception:
        return {}


def find_value(obj, keys):

    if isinstance(obj, dict):

        for key, value in obj.items():

            if key.lower() in keys:
                return value

            result = find_value(value, keys)

            if result is not None:
                return result

    elif isinstance(obj, (list, tuple)):

        for value in obj:

            result = find_value(value, keys)

            if result is not None:
                return result

    return None


def to_int(value):

    try:
        return int(value)
    except (ValueError, TypeError):
        return None


async def send_box(app, username, event):

    raw = event_to_dict(event)

    # İlk testlərdə sandıq strukturunu logda göstərir
    log.info("SANDIQ EVENT: %s", raw)

    coins = to_int(
        find_value(
            raw,
            {
                "coins",
                "coin_count",
                "coin_amount",
                "diamond_count"
            }
        )
    )

    people = to_int(
        find_value(
            raw,
            {
                "people",
                "people_count",
                "winner_count",
                "user_count"
            }
        )
    )

    duration = to_int(
        find_value(
            raw,
            {
                "duration",
                "wait_time",
                "wait_seconds",
                "countdown"
            }
        )
    )

    box_id = find_value(
        raw,
        {
            "envelope_id",
            "treasure_box_id",
            "box_id"
        }
    )

    if box_id is not None:
        key = f"{username}:{box_id}"

        if key in seen_boxes:
            return

        seen_boxes.add(key)

        if len(seen_boxes) > 5000:
            seen_boxes.clear()
            seen_boxes.add(key)

    data["total_boxes"] += 1
    save_data()

    # Məlumat gəlməyibsə uydurma rəqəm yazmır
    coin_text = (
        str(coins)
        if coins is not None
        else "Məlum deyil"
    )

    people_text = (
        str(people)
        if people is not None
        else "Məlum deyil"
    )

    time_text = (
        f"{duration} saniyə"
        if duration is not None
        else "Məlum deyil"
    )

    # VIP və FREE seçimi
    if coins is not None and coins >= VIP_MIN_COINS:
        group_id = VIP_GROUP_ID
        box_type = "💎 VIP SANDIQ"
    else:
        group_id = FREE_GROUP_ID
        box_type = "🎁 YENİ SANDIQ"

    if not group_id:
        log.warning("Qrup ID əlavə edilməyib.")
        return

    text = (
        f"{box_type}\n\n"
        f"🪙 Jeton: {coin_text}\n"
        f"👥 Nəfər: {people_text}\n"
        f"⏳ Vaxt: {time_text}\n"
        f"📡 Hesab: @{username}\n\n"
        f"🔗 CANLI YAYIMA KEÇ"
    )

    keyboard = {
        "inline_keyboard": [[
            {
                "text": "🎁 SANDIĞA GET",
                "url": f"https://www.tiktok.com/@{username}/live"
            }
        ]]
    }

    try:
        await app.bot.send_message(
            chat_id=group_id,
            text=text,
            reply_markup=keyboard,
            disable_web_page_preview=True
        )

        log.info("Sandıq göndərildi: @%s", username)

    except Exception as e:
        log.error("Telegram göndərmə xətası: %s", e)

# =====================
# TIKTOK İZLƏYİCİ
# =====================

async def watch_live(app, username):

    client = None

    try:
        client = TikTokLiveClient(
            unique_id=username,
            sign_api_key=EULER_API_KEY
        )

        @client.on(EnvelopeEvent)
        async def on_envelope(event):
            await send_box(
                app,
                username,
                event
            )

        log.info("Bağlanır: @%s", username)

        await client.start()

    except asyncio.CancelledError:
        log.info("Bağlantı dayandırıldı: @%s", username)

    except Exception as e:
        log.warning(
            "@%s bağlantı xətası: %s",
            username,
            e
        )

    finally:

        if client is not None:
            try:
                await client.disconnect()
            except Exception:
                pass

        active_lives.pop(username, None)

# =====================
# AVTOMATİK AXTARIŞ
# =====================

async def scanner(app):

    while True:

        try:

            if scanner_enabled:

                for username in data["accounts"]:

                    if len(active_lives) >= MAX_LIVES:
                        break

                    if username not in active_lives:

                        task = asyncio.create_task(
                            watch_live(app, username)
                        )

                        active_lives[username] = task

                        await asyncio.sleep(2)

        except Exception as e:
            log.error("Scanner xətası: %s", e)

        # Bağlanmayan hesabları 60 saniyədən
        # sonra yenidən yoxlayır
        await asyncio.sleep(60)

# =====================
# AXTARIŞI BAŞLAT
# =====================

async def start_scan(update, context):

    global scanner_enabled

    if not await admin_only(update):
        return

    scanner_enabled = True

    await update.message.reply_text(
        "🟢 Sandıq axtarışı başladıldı."
    )

# =====================
# AXTARIŞI DAYANDIR
# =====================

async def stop_scan(update, context):

    global scanner_enabled

    if not await admin_only(update):
        return

    scanner_enabled = False

    for task in list(active_lives.values()):
        task.cancel()

    await update.message.reply_text(
        "🔴 Sandıq axtarışı dayandırıldı."
    )

# =====================
# HELP
# =====================

async def help_command(update, context):

    await start(update, context)

# =====================
# BOT BAŞLAYANDA
# =====================

async def post_init(app):

    app.bot_data["scanner_task"] = asyncio.create_task(
        scanner(app)
    )

    log.info("🎁 SANDIQ BOTU AKTİVDİR")

# =====================
# BOT BAĞLANANDA
# =====================

async def post_shutdown(app):

    scanner_task = app.bot_data.get("scanner_task")

    if scanner_task:
        scanner_task.cancel()

    for task in list(active_lives.values()):
        task.cancel()

    await asyncio.gather(
        *list(active_lives.values()),
        return_exceptions=True
    )

# =====================
# ƏSAS FUNKSİYA
# =====================

def main():

    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN əlavə edilməyib!")

    if not EULER_API_KEY:
        raise ValueError("EULER_API_KEY əlavə edilməyib!")

    if not ADMIN_ID:
        raise ValueError("ADMIN_ID əlavə edilməyib!")

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    app.add_handler(
        CommandHandler("start", start)
    )

    app.add_handler(
        CommandHandler("help", help_command)
    )

    app.add_handler(
        CommandHandler("addlive", add_live)
    )

    app.add_handler(
        CommandHandler("removelive", remove_live)
    )

    app.add_handler(
        CommandHandler("lives", lives)
    )

    app.add_handler(
        CommandHandler("stats", stats)
    )

    app.add_handler(
        CommandHandler("id", group_id)
    )

    app.add_handler(
        CommandHandler("startscan", start_scan)
    )

    app.add_handler(
        CommandHandler("stopscan", stop_scan)
    )

    app.run_polling(
        drop_pending_updates=True
    )


if __name__ == "__main__":
    main()
