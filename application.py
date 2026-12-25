import logging
import os
import sqlite3
import time

import requests

# VerTube Bale Bot
TOKEN = os.getenv("BALE_BOT_TOKEN", "").strip()
ADMIN_ID = "448424297"
SITE_URL = "https://dl-360.s3-website.ir-central1.arvanstorage.ir"
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vertube.db")
API_URL = f"https://tapi.bale.ai/bot{TOKEN}/" if TOKEN else ""

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
http = requests.Session()


def db_connect():
    return sqlite3.connect(DB_PATH, timeout=20)


def init_db():
    with db_connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                chat_id TEXT PRIMARY KEY,
                first_seen TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.commit()


def save_user(chat_id):
    with db_connect() as db:
        db.execute(
            "INSERT OR IGNORE INTO users (chat_id) VALUES (?)",
            (str(chat_id),),
        )
        db.commit()


def get_users():
    with db_connect() as db:
        return [
            row[0]
            for row in db.execute("SELECT chat_id FROM users").fetchall()
        ]


def api(method, payload=None):
    if not TOKEN:
        raise RuntimeError("BALE_BOT_TOKEN is not configured")

    response = http.post(
        API_URL + method,
        json=payload or {},
        timeout=35,
    )
    response.raise_for_status()
    data = response.json()

    if not data.get("ok"):
        logging.warning("Bale API returned an error for %s: %s", method, data)
    return data


def send_message(chat_id, text, reply_markup=None):
    payload = {"chat_id": chat_id, "text": text}
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup

    try:
        result = api("sendMessage", payload)
        return bool(result and result.get("ok"))
    except (requests.RequestException, ValueError, RuntimeError) as exc:
        logging.warning("Could not send message to %s: %s", chat_id, exc)
        return False


def main_keyboard():
    return {
        "inline_keyboard": [[
            {
                "text": "▶️ ورود به ورتیوب",
                "web_app": {"url": SITE_URL},
            }
        ]]
    }


WELCOME_TEXT = (
    "سلام! 👋\n\n"
    "به ربات رسمی ورتیوب خوش اومدی!\n\n"
    "🎬 ورتیوب؛ دنیای ویدیوها\n"
    "برای ورود روی دکمه زیر بزن."
)

HELP_TEXT = (
    "📌 راهنمای ربات ورتیوب\n\n"
    "/start - شروع ربات و دریافت لینک ورتیوب\n"
    "/help - نمایش راهنما\n\n"
    "دستور مدیریتی:\n"
    "/pmh متن پیام - ارسال پیام همگانی (فقط ادمین)"
)


def handle_start(message):
    chat_id = message["chat"]["id"]
    save_user(chat_id)
    send_message(chat_id, WELCOME_TEXT, main_keyboard())


def handle_help(message):
    send_message(message["chat"]["id"], HELP_TEXT)


def handle_broadcast(message, sender_id):
    chat_id = message["chat"]["id"]

    if str(sender_id) != ADMIN_ID:
        send_message(chat_id, "⛔ اجازه استفاده از این دستور را نداری.")
        return

    parts = message.get("text", "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        send_message(
            chat_id,
            "❌ متن پیام را وارد کن.\n\n"
            "مثال:\n/pmh سلام! ورتیوب به‌روزرسانی شد."
        )
        return

    users = get_users()
    if not users:
        send_message(chat_id, "هنوز کاربری ثبت نشده است.")
        return

    text_to_send = parts[1].strip()
    send_message(chat_id, f"📤 ارسال پیام به {len(users)} کاربر شروع شد...")

    sent = 0
    failed = 0
    for user_id in users:
        if send_message(user_id, text_to_send):
            sent += 1
        else:
            failed += 1
        time.sleep(0.08)

    send_message(
        chat_id,
        "✅ ارسال همگانی تمام شد!\n\n"
        f"👥 کل کاربران: {len(users)}\n"
        f"✅ موفق: {sent}\n"
        f"❌ ناموفق: {failed}",
    )


def handle_update(update):
    message = update.get("message")
    if not message:
        return

    text = message.get("text", "").strip()
    if not text:
        return

    chat = message.get("chat") or {}
    sender = message.get("from") or {}
    chat_id = chat.get("id")
    sender_id = sender.get("id")

    if chat_id is None or sender_id is None:
        return

    # Store only private-chat users for the personal broadcast list.
    if chat.get("type") == "private":
        save_user(chat_id)

    command = text.split(maxsplit=1)[0].split("@")[0]

    if command == "/start":
        handle_start(message)
    elif command == "/help":
        handle_help(message)
    elif command == "/pmh":
        handle_broadcast(message, sender_id)


def main():
    if not TOKEN:
        raise RuntimeError(
            "Missing BALE_BOT_TOKEN. Add it in GitHub repository secrets."
        )

    init_db()

    me = api("getMe")
    if not me.get("ok"):
        raise RuntimeError(f"Could not connect to Bale API: {me}")

    bot_name = (me.get("result") or {}).get("username", "VerTube")
    logging.info("Started %s", bot_name)

    offset = None
    while True:
        try:
            payload = {"timeout": 20}
            if offset is not None:
                payload["offset"] = offset

            result = api("getUpdates", payload)
            if not result.get("ok"):
                time.sleep(3)
                continue

            for update in result.get("result", []):
                update_id = update.get("update_id")
                if update_id is not None:
                    offset = update_id + 1

                try:
                    handle_update(update)
                except Exception:
                    logging.exception("Failed to process update")

        except KeyboardInterrupt:
            logging.info("Stopping cleanly; SQLite data is already committed.")
            break
        except requests.RequestException:
            logging.exception("Network/API error; retrying shortly")
            time.sleep(4)
        except Exception:
            logging.exception("Unexpected polling error")
            time.sleep(4)


if __name__ == "__main__":
    main()
