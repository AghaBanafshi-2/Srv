import requests
import time
import json
import os
import random

# ================== تنظیمات ==================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "420683906:6vg0nHWyUpvzlQYAPQGuu4VMQino7rDpmLY")
BOT_NAME = "پادشاه شیرها"
ADMIN_ID = 448424297
API = f"https://tapi.bale.ai/bot{BOT_TOKEN}"
DB_PATH = "shir_padeshah.json"

# ================== حافظه دائمی ==================
def load_db():
    if not os.path.exists(DB_PATH):
        return {"users": {}, "groups": {}, "last_offset": None}
    with open(DB_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    if "users" not in data:
        data = {"users": data, "groups": {}, "last_offset": None}
    data.setdefault("groups", {})
    data.setdefault("last_offset", None)
    return data

def save_db(db):
    with open(DB_PATH, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

def get_user(db, uid):
    uid = str(uid)
    defaults = {
        "name": "",
        "points": 0,
        "bank": 0,
        "last_bank_interest": 0,
        "roars": 0,
        "level": 1,
        "last_roar": 0,
        "last_daily": 0,
        "last_lottery": 0,
        "wild_lions": 0,
        "married_to": None,
        "gifts": 0,
        "hidden": False,
        "locked": False,
        "title": None,
        "home": False,
        "style": {"bg": None, "avatar": None},
        "duels_won": 0,
        "roar_upgrade": 1,
        "vip": False,
        "vip_until": 0,
    }
    if uid not in db["users"]:
        db["users"][uid] = defaults.copy()
    else:
        u = db["users"][uid]
        for key, val in defaults.items():
            if key not in u:
                u[key] = val
    return db["users"][uid]

def get_group(db, gid):
    gid = str(gid)
    if gid not in db["groups"]:
        db["groups"][gid] = {"roars": 0, "wild_lions": 0}
    return db["groups"][gid]

def level_from_roars(roars):
    if roars < 10: return 1
    if roars < 25: return 2
    if roars < 50: return 3
    if roars < 100: return 4
    if roars < 200: return 5
    return 5 + (roars - 200) // 150

def roars_to_next(roars):
    nxt = {1: 10, 2: 25, 3: 50, 4: 100, 5: 200}
    lv = level_from_roars(roars)
    if lv in nxt:
        return nxt[lv] - roars
    return (lv + 1) * 150 - roars

# ================== VIP ==================
def is_vip(db, uid):
    u = get_user(db, uid)
    if not u.get("vip"):
        return False
    if u.get("vip_until", 0) and time.time() > u["vip_until"]:
        u["vip"] = False
        save_db(db)
        return False
    return True

# ================== سود بانکی ==================
def calc_bank_interest(bank_amount):
    if bank_amount < 1000:
        return 0
    return int(bank_amount * 0.05) + int(bank_amount * 0.01)

def apply_bank_interest(db, uid):
    u = get_user(db, uid)
    now = time.time()
    last = u.get("last_bank_interest", 0)
    if now - last < 86400:
        return 0
    if u["bank"] < 1000:
        return 0
    interest = calc_bank_interest(u["bank"])
    u["bank"] += interest
    u["last_bank_interest"] = now
    save_db(db)
    return interest

# ================== API ==================
def get_updates(offset=None, timeout=25):
    params = {"timeout": timeout}
    if offset:
        params["offset"] = offset
    try:
        r = requests.get(f"{API}/getUpdates", params=params, timeout=timeout + 10)
        return r.json().get("result", [])
    except Exception:
        return []

def send_message(chat_id, text, reply_markup=None, reply_to=None, retries=3):
    data = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    if reply_markup:
        data["reply_markup"] = reply_markup
    if reply_to:
        data["reply_to_message_id"] = reply_to
    for i in range(retries):
        try:
            r = requests.post(f"{API}/sendMessage", json=data, timeout=30)
            if r.status_code == 200:
                return r
        except Exception:
            time.sleep(1)
    return None

def send_photo(chat_id, photo_id, caption=None, reply_markup=None, parse_mode="HTML", retries=3):
    data = {"chat_id": chat_id, "photo": photo_id}
    if caption:
        data["caption"] = caption
        data["parse_mode"] = parse_mode
    if reply_markup:
        data["reply_markup"] = reply_markup
    for i in range(retries):
        try:
            r = requests.post(f"{API}/sendPhoto", json=data, timeout=30)
            if r.status_code == 200:
                return r
        except Exception:
            time.sleep(1)
    return None

def answer_callback(cb_id, text=""):
    try:
        requests.post(f"{API}/answerCallbackQuery",
                      json={"callback_query_id": cb_id, "text": text}, timeout=10)
    except Exception:
        pass

def delete_message(chat_id, message_id):
    try:
        requests.post(f"{API}/deleteMessage",
                      json={"chat_id": chat_id, "message_id": message_id}, timeout=10)
    except Exception:
        pass

def get_user_photo(uid):
    try:
        r = requests.get(f"{API}/getUserProfilePhotos",
                         params={"user_id": uid, "limit": 1}, timeout=10)
        data = r.json()
        if data.get("ok") and data["result"]["total_count"] > 0:
            photos = data["result"]["photos"]
            if photos and photos[0]:
                return photos[0][-1]["file_id"]
    except Exception:
        pass
    return None

# ================== دکمه شیشه‌ای ==================
def main_keyboard(uid):
    return {
        "inline_keyboard": [
            [{"text": "🦁 غرش کن", "callback_data": f"roar:{uid}"}],
            [{"text": "🪪 پروفایل", "callback_data": f"profile:{uid}"}],
            [{"text": "🎁 شانس روزانه", "callback_data": f"daily:{uid}"}],
            [{"text": "🎰 قرعه‌کشی", "callback_data": f"lottery:{uid}"}],
            [{"text": "🦁⬆️ ارتقای غرش", "callback_data": f"upgrade:{uid}"}],
            [{"text": "🏆 برترین‌ها", "callback_data": f"top:{uid}"}],
            [{"text": "✍️ ماموریت‌ها", "callback_data": f"missions:{uid}"}],
            [{"text": "🛍 فروشگاه", "callback_data": f"shop:{uid}"}],
            [{"text": "🏦 بانک", "callback_data": f"bank:{uid}"}],
            [{"text": "📚 قوانین", "callback_data": f"rules:{uid}"}]
        ]
    }

def upgrade_keyboard(uid):
    return {
        "inline_keyboard": [
            [{"text": "🦁⬆️ ارتقا بده", "callback_data": f"do_upgrade:{uid}"}],
            [{"text": "🔙 برگشت", "callback_data": f"back:{uid}"}]
        ]
    }

# ================== متن‌ها ==================
WELCOME = f"""╭━━━━━━━ 👑🦁 ━━━━━━━╮
   <b>{BOT_NAME}</b>
╰━━━━━━━ 🌍 ━━━━━━━╯

🌘 در این دشت بزرگ،
هر شیر نری برای زنده موندن
اول از همه باید یه کار مهم انجام بده..

🦁 باید «غرش» کنه

━━━━━━━━━━━━━━━━━━

🪙 هر بار که توی گروه غرش کنی،
مقداری «غرش‌پوینت» میگیری

⌛️ بعد از هر غرش باید
کمی استراحت کنی
در سطح 1 این استراحت 30 ثانیه است

⚡ هرچی سطحت بالاتر بره،
پوینت هر غرش بیشتر
و استراحتت کوتاه‌تر میشه

🦁 هر 25 غرشی که توی یه گروه
گفته بشه، یه شیر وحشی پیدا میشه

━━━━━━━━━━━━━━━━━━

✨ همین حالا غرش کن
و قدم به دنیای شیرها بذار 🦁🌍

📌 دستورات توی گروه:
▫️ غرش — گرفتن غرش‌پوینت
▫️ پروفایل — کارت پروفایل
▫️ شانس روزانه — جایزه تصادفی
▫️ قرعه‌کشی — شانس ویژه
▫️ ارتقای غرش — قوی‌تر کردن غرش
▫️ برترین‌ها — جدول برترین‌ها
▫️ ماموریت‌های شیری — ماموریت‌ها
▫️ قوانین شیری — قوانین بازی"""

RULES = """╭━━━━━━━ 📚 ━━━━━━━╮
   <b>قوانین پادشاه شیرها</b>
╰━━━━━━━ 🦁 ━━━━━━━╯

🦁 هر غرش = 1 تجربه + 10 غرش‌پوینت

⌛️ استراحت بین غرش‌ها
▫️ سطح 1: 30 ثانیه
▫️ VIP: 15 ثانیه

🪙 غرش‌پوینت = قدرت توی دنیای شیرها

🏦 بانک شیری
▫️ هر روز سود 5% + 1% پاداش
▫️ حداقل 1000 🪙 برای سود

💍 همسر شیری
▫️ با /marry @user
▫️ یا ریپلای روی پیام طرف + /marry

💔 طلاق
▫️ با /divorce

🎁 گیفت
▫️ با /gift @user

👑 لقب
▫️ با /title لقب

👀 مخفی کردن
▫️ با /hide

🔒 قفل کردن
▫️ با /lock

⚔️ دوئل
▫️ با /duel @user

🦁⬆️ ارتقای غرش
▫️ با دکمه «ارتقای غرش»

👑 VIP
▫️ کول‌داون 15 ثانیه
▫️ پوینت 2x
▫️ مزایای ویژه

━━━━━━━━━━━━━━━━━━

🦁 هر 25 غرش توی گروه
= یه شیر وحشی پیدا میشه!

━━━━━━━━━━━━━━━━━━

❤️ با احترام به قوانین،
از دنیای شیرها لذت ببر!"""

MISSIONS_TEXT = """╭━━━━━━━ ✍️ ━━━━━━━╮
   <b>ماموریت‌های شیری</b>
╰━━━━━━━ 📅 ━━━━━━━╯

📅 روزانه (3 ماموریت)
▫️ 5 بار غرش کن
▫️ 1 شیر وحشی پیدا کن
▫️ 100 غرش‌پوینت جمع کن

📅 هفتگی (5 ماموریت)
▫️ 25 بار غرش کن
▫️ 3 شیر وحشی پیدا کن
▫️ 500 غرش‌پوینت جمع کن

━━━━━━━━━━━━━━━━━━

🎯 پیشرفتت خودکار حساب میشه
🪙 برای هر ماموریت تموم شده
   غرش‌پوینت میگیری

(به زودی فعال میشه) 🦁"""

SHOP_TEXT = """╭━━━━━━━ 🛍 ━━━━━━━╮
   <b>فروشگاه استایل</b>
╰━━━━━━━ 🎨 ━━━━━━━╯

📢 برای دیدن استایل‌ها به کانال ما بیا:

👉 @padeshah_shir

━━━━━━━━━━━━━━━━━━

🔡 معمولی
💠 کمیاب
🔮 حماسی
🔥 افسانه‌ای

━━━━━━━━━━━━━━━━━━

🦁 استایل مورد علاقه‌ت رو انتخاب کن!"""

VIP_KIT = """👑 <b>کیت VIP شیر</b>

━━━━━━━━━━━━━━━━━━

🎁 <b>مزایای VIP:</b>

⏱ کول‌داون: 15 ثانیه (به جای 30)
🪙 پوینت هر غرش: 2x
⭐️ ارتقا سریع‌تر
🏆 اولویت در جدول
🎨 استایل ویژه VIP
💎 پوینت روزانه بیشتر
🎰 قرعه‌کشی ویژه
🦁 شیر وحشی 2x

━━━━━━━━━━━━━━━━━━

📢 برای خرید VIP به کانال بیا:

👉 @padeshah_shir

━━━━━━━━━━━━━━━━━━

👑 پادشاه شیرها"""

VIP_PAYMENT_SUCCESS = """╭━━━━━━━ 💳 ━━━━━━━╮
   <b>پرداخت موفق!</b>
╰━━━━━━━ ✅ ━━━━━━━╯

🎉 پرداخت VIP با موفقیت انجام شد!

━━━━━━━━━━━━━━━━━━

👑 اشتراک VIP شما
تا دقایقی دیگر فعال می‌شود

⏳ لطفاً کمی صبر کنید...

━━━━━━━━━━━━━━━━━━

📢 هرگونه سوال:
👉 @padeshah_shir

━━━━━━━━━━━━━━━━━━

🦁 پادشاه شیرها"""

VIP_SURVEY = """╭━━━━━━━ 📊 ━━━━━━━╮
   نظرسنجی رضایت
╰━━━━━━━ 👑 ━━━━━━━╯

🎉 ممنون که VIP خریدید!

━━━━━━━━━━━━━━━━━━

👑 آیا از اشتراک VIP
رضایت دارید؟

━━━━━━━━━━━━━━━━━━

😍 عالی
🙂 خوب
😐 معمولی
😞 ضعیف
😡 بد

━━━━━━━━━━━━━━━━━━

📢 نظر شما برای ما مهمه!
👉 @padeshah_shir

━━━━━━━━━━━━━━━━━━

🦁 پادشاه شیرها"""

# ================== منطق بازی ==================
COOLDOWN = 30
ROAR_POINTS = 10

def handle_roar(db, uid, chat_id, gid=None):
    u = get_user(db, uid)
    now = time.time()
    vip = is_vip(db, uid)
    cooldown = 15 if vip else COOLDOWN
    if now - u["last_roar"] < cooldown:
        rem = int(cooldown - (now - u["last_roar"]))
        send_message(chat_id, f"😴 {rem} ثانیه صبر کن تا غرش بعدی!")
        return

    u["roars"] += 1
    u["last_roar"] = now
    old_lv = u["level"]
    u["level"] = level_from_roars(u["roars"])

    up = u.get("roar_upgrade", 1)
    points_per_roar = 10 + (up * 5)
    if vip:
        points_per_roar *= 2

    u["points"] += points_per_roar
    save_db(db)

    msg = f"🦁 غرشیدی!\n\n🪙 +{points_per_roar} غرش‌پوینت\n⭐️ سطح {u['level']} | 🪙 {u['points']}"
    if vip:
        msg += "\n👑 VIP فعال!"

    if u["level"] > old_lv:
        bonus = u["level"] * 50
        u["points"] += bonus
        save_db(db)
        msg += f"\n\n🎉 سطح {u['level']}! +{bonus} 🪙"

    send_message(chat_id, msg)

    if gid:
        g = get_group(db, gid)
        g["roars"] += 1
        if g["roars"] % 25 == 0:
            g["wild_lions"] += 1
            u["wild_lions"] += 1
            save_db(db)
            send_message(chat_id, f"🦁✨ <b>شیر وحشی پیدا شد!</b> ({u['wild_lions']} 🦁)")

def handle_daily(db, uid, chat_id):
    u = get_user(db, uid)
    now = time.time()
    if now - u["last_daily"] < 86400:
        rem = int(86400 - (now - u["last_daily"]))
        h, m = divmod(rem // 60, 60)
        send_message(chat_id, f"😴 شانس روزانه: {h} ساعت و {m} دقیقه دیگه!")
        return
    u["last_daily"] = now
    prize = random.choice([50, 100, 150, 200, 300, 500])
    if is_vip(db, uid):
        prize *= 2
    u["points"] += prize
    save_db(db)
    send_message(chat_id, f"""╭━━━━━━━ 🎁 ━━━━━━━╮
   <b>شانس روزانه!</b>
╰━━━━━━━ ✨ ━━━━━━━╯

🎉 تبریک!
🪙 +{prize} غرش‌پوینت گرفتی!

━━━━━━━━━━━━━━━━━━

🪙 پوینت جدید: {u['points']}

━━━━━━━━━━━━━━━━━━

🦁 فردا دوباره بیا!""")

def handle_lottery(db, uid, chat_id):
    u = get_user(db, uid)
    now = time.time()
    if now - u["last_lottery"] < 43200:
        rem = int(43200 - (now - u["last_lottery"]))
        h, m = divmod(rem // 60, 60)
        send_message(chat_id, f"🎰 قرعه‌کشی: {h} ساعت و {m} دقیقه دیگه!")
        return
    u["last_lottery"] = now
    prize = random.choice([100, 200, 500, 1000, 2000, 5000])
    if is_vip(db, uid):
        prize *= 2
    u["points"] += prize
    save_db(db)
    send_message(chat_id, f"""╭━━━━━━━ 🎰 ━━━━━━━╮
   <b>قرعه‌کشی!</b>
╰━━━━━━━ 🎉 ━━━━━━━╯

🎊 برنده شدی!
🪙 +{prize} غرش‌پوینت

━━━━━━━━━━━━━━━━━━

🪙 پوینت جدید: {u['points']}

━━━━━━━━━━━━━━━━━━

🦁 شانس یارت!""")

def handle_upgrade_menu(db, uid, chat_id):
    u = get_user(db, uid)
    up = u.get("roar_upgrade", 1)
    points_per_roar = 10 + (up * 5)
    if up >= 10:
        send_message(chat_id, f"""╭━━━━━━━ 🦁⬆️ ━━━━━━━╮
   <b>ارتقای غرش</b>
╰━━━━━━━ ✨ ━━━━━━━╯

🦁 سطح ارتقا: {up} (حداکثر)
🪙 پوینت هر غرش: {points_per_roar}

━━━━━━━━━━━━━━━━━━

🦁 غرشت به حداکثر قدرت رسیده!""")
        return
    cost = up * 100
    send_message(chat_id, f"""╭━━━━━━━ 🦁⬆️ ━━━━━━━╮
   <b>ارتقای غرش</b>
╰━━━━━━━ ✨ ━━━━━━━╯

🦁 سطح ارتقا: {up} → {up + 1}
🪙 پوینت هر غرش: {points_per_roar} → {points_per_roar + 5}

━━━━━━━━━━━━━━━━━━

💰 هزینه: {cost} 🪙
🪙 پوینت تو: {u['points']}

━━━━━━━━━━━━━━━━━━

👇 برای ارتقا دکمه رو بزن!""", reply_markup=upgrade_keyboard(uid))

def handle_upgrade_do(db, uid, chat_id):
    u = get_user(db, uid)
    up = u.get("roar_upgrade", 1)
    if up >= 10:
        send_message(chat_id, "🦁 ارتقای غرش به حداکثر رسیده! (سطح 10)")
        return
    cost = up * 100
    if u["points"] < cost:
        send_message(chat_id, f"🪙 پوینت کافی نداری!\n\n💰 هزینه: {cost} 🪙\n🪙 پوینت تو: {u['points']}")
        return
    u["points"] -= cost
    u["roar_upgrade"] = up + 1
    save_db(db)
    new_points = 10 + (u["roar_upgrade"] * 5)
    send_message(chat_id, f"""╭━━━━━━━ 🦁⬆️ ━━━━━━━╮
   <b>ارتقای غرش!</b>
╰━━━━━━━ ✨ ━━━━━━━╯

🎉 ارتقا موفق!
🦁 سطح ارتقا: {u['roar_upgrade']}
🪙 پوینت هر غرش: {new_points}

━━━━━━━━━━━━━━━━━━

💰 هزینه: {cost} 🪙
🪙 پوینت جدید: {u['points']}

━━━━━━━━━━━━━━━━━━

🦁 غرشت قوی‌تر شد!""", reply_markup=main_keyboard(uid))

def handle_top(db, chat_id):
    users = db["users"]
    top = sorted(users.items(), key=lambda x: x[1]["points"], reverse=True)[:10]
    if not top:
        send_message(chat_id, "🏆 هنوز کسی بازی نکرده!")
        return
    msg = """╭━━━━━━━ 🏆 ━━━━━━━╮
   <b>جدول برترین‌ها</b>
╰━━━━━━━ 👑 ━━━━━━━╯

"""
    medals = ["🥇", "🥈", "🥉"]
    for i, (uid, u) in enumerate(top, 1):
        medal = medals[i - 1] if i <= 3 else f"{i}."
        msg += f"{medal} {u['name'] or 'شیر ناشناس'} — {u['points']} 🪙\n"
    msg += "\n━━━━━━━━━━━━━━━━━━\n\n🦁 پادشاه دشت کیست؟"
    send_message(chat_id, msg)

def profile_text(db, uid):
    u = get_user(db, uid)
    nxt = roars_to_next(u["roars"])
    married = "ندارد"
    if u["married_to"]:
        m = get_user(db, u["married_to"])
        married = m["name"] or "شیر ناشناس"
    up = u.get("roar_upgrade", 1)
    points_per_roar = 10 + (up * 5)
    vip = is_vip(db, uid)
    vip_line = "👑 VIP فعال" if vip else "👑 VIP ندارد"
    return f"""╭━━━━━━━ 🪪 ━━━━━━━╮
   <b>پروفایل شیری</b>
╰━━━━━━━ 🦁 ━━━━━━━╯

🦁 نام: {u['name'] or 'شیر ناشناس'}
👑 لقب: {u['title'] or 'ندارد'}
{vip_line}

━━━━━━━━━━━━━━━━━━

🪙 غرش‌پوینت: {u['points']}
🏦 بانک: {u['bank']}
🦁 غرش‌ها: {u['roars']}
⭐️ سطح: {u['level']}
🦁 شیر وحشی: {u['wild_lions']}
⚔️ دوئل‌های برده: {u['duels_won']}
🦁⬆️ ارتقای غرش: {up} (هر غرش {points_per_roar} 🪙)

📈 تا سطح بعدی: {nxt} غرش

━━━━━━━━━━━━━━━━━━

💍 همسر: {married}
🎁 گیفت: {u['gifts']}
🏠 خونه: {'آماده' if u['home'] else 'ندارد'}

━━━━━━━━━━━━━━━━━━

👀 مخفی: {'بله' if u['hidden'] else 'خیر'}
🔒 قفل: {'بله' if u['locked'] else 'خیر'}"""

def bank_text(db, uid):
    u = get_user(db, uid)
    interest = apply_bank_interest(db, uid)
    u = get_user(db, uid)
    potential = calc_bank_interest(u["bank"])
    if interest > 0:
        extra = f"\n💰 سود امروز: +{interest} 🪙"
    else:
        extra = f"\n💰 سود بعدی: +{potential} 🪙"
    return f"""╭━━━━━━━ 🏦 ━━━━━━━╮
   <b>بانک شیری</b>
╰━━━━━━━ 🪙 ━━━━━━━╯

🪙 موجودی: {u['points']} غرش‌پوینت
🏦 بانک: {u['bank']} غرش‌پوینت

━━━━━━━━━━━━━━━━━━
{extra}
📈 نرخ سود: 5% + 1% پاداش

━━━━━━━━━━━━━━━━━━

📥 واریز: /deposit مبلغ
📤 برداشت: /withdraw مبلغ

━━━━━━━━━━━━━━━━━━

🏦 هرچی پول بیشتر بمونه،
سود بیشتری می‌گیری!"""

def stats_text(db, chat_id):
    users = db["users"]
    total_users = len(users)
    total_roars = sum(u["roars"] for u in users.values())
    total_points = sum(u["points"] for u in users.values())
    return f"""╭━━━━━━━ 📊 ━━━━━━━╮
   <b>آمار پادشاه شیرها</b>
╰━━━━━━━ 🦁 ━━━━━━━╯

👥 کاربران: {total_users}
🦁 کل غرش‌ها: {total_roars}
🪙 کل پوینت‌ها: {total_points}

━━━━━━━━━━━━━━━━━━

🦁 پادشاه دشت در حال رشد!"""

# ================== پردازش پیام ==================
def handle_message(db, msg):
    chat_id = msg["chat"]["id"]
    chat_type = msg["chat"].get("type", "private")
    gid = chat_id if chat_type != "private" else None
    uid = msg["from"]["id"]
    text = (msg.get("text") or "").strip()
    u = get_user(db, uid)
    u["name"] = msg["from"].get("first_name", "")
    save_db(db)

    low = text.lower()

    # 🔒 دستور مخفی ادمین
    if text.startswith("/coingereftamdayii"):
        if uid != ADMIN_ID:
            return
        parts = text.split()
        if len(parts) < 2:
            delete_message(chat_id, msg["message_id"])
            return
        try:
            amt = int(parts[1])
        except:
            delete_message(chat_id, msg["message_id"])
            return
        u["points"] += amt
        save_db(db)
        delete_message(chat_id, msg["message_id"])
        return

    # 👑 VIP ادمین
    if text.startswith("/givevip"):
        if uid != ADMIN_ID:
            return
        parts = text.split()
        if len(parts) < 2:
            send_message(chat_id, "👑 /givevip (ایدی عددی)")
            return
        try:
            target_id = str(int(parts[1]))
        except:
            send_message(chat_id, "❌ ایدی عددی درست بفرست!")
            return
        target = get_user(db, target_id)
        target["vip"] = True
        target["vip_until"] = time.time() + 30 * 86400
        save_db(db)
        send_message(chat_id, f"👑 VIP به {target_id} داده شد! (30 روز)")
        return

    if chat_type == "private":
        if text.startswith("/start"):
            send_message(chat_id, WELCOME, reply_markup=main_keyboard(uid))
        return

    # 1. اول پروفایل
    if text in ("غرش‌هام", "غرش هام", "غرشام", "پروفایل"):
        photo_id = get_user_photo(uid)
        caption = profile_text(db, uid)
        if photo_id:
            send_photo(chat_id, photo_id, caption=caption, reply_markup=main_keyboard(uid))
        else:
            send_message(chat_id, caption, reply_markup=main_keyboard(uid))
        return

    # 2. غرش
    if text == "غرش" or low == "roar":
        handle_roar(db, uid, chat_id, gid)
        return

    # 3. ارتقای غرش
    if text in ("ارتقا غرش", "ارتقای غرش", "ارتقا"):
        handle_upgrade_menu(db, uid, chat_id)
        return

    if text in ("شانس روزانه", "daily"):
        handle_daily(db, uid, chat_id)
        return

    if text in ("قرعه‌کشی", "lottery"):
        handle_lottery(db, uid, chat_id)
        return

    if text in ("برترین‌ها", "top"):
        handle_top(db, chat_id)
        return

    if text in ("آمار", "stats"):
        send_message(chat_id, stats_text(db, chat_id))
        return

    if text == "قوانین شیری":
        send_message(chat_id, RULES)
        return

    if text == "ماموریت‌های شیری":
        send_message(chat_id, MISSIONS_TEXT)
        return

    if text == "فروشگاه شیری":
        send_message(chat_id, SHOP_TEXT)
        return

    if text == "بانک شیری":
        send_message(chat_id, bank_text(db, uid))
        return

    if text in ("کیت VIP", "vip"):
        send_message(chat_id, VIP_KIT)
        return

    if text.startswith("/deposit"):
        apply_bank_interest(db, uid)
        parts = text.split()
        if len(parts) < 2: return
        try: amt = int(parts[1])
        except: return
        if amt > u["points"]: return
        u["points"] -= amt
        u["bank"] += amt
        save_db(db)
        send_message(chat_id, f"🏦 {amt} غرش‌پوینت واریز شد!")
        return

    if text.startswith("/withdraw"):
        apply_bank_interest(db, uid)
        parts = text.split()
        if len(parts) < 2: return
        try: amt = int(parts[1])
        except: return
        if amt > u["bank"]: return
        u["bank"] -= amt
        u["points"] += amt
        save_db(db)
        send_message(chat_id, f"🏦 {amt} غرش‌پوینت برداشت شد!")
        return

    if text.startswith("/hide"):
        u["hidden"] = not u["hidden"]
        save_db(db)
        send_message(chat_id, f"👀 مخفی: {'بله' if u['hidden'] else 'خیر'}")
        return

    if text.startswith("/lock"):
        u["locked"] = not u["locked"]
        save_db(db)
        send_message(chat_id, f"🔒 قفل: {'بله' if u['locked'] else 'خیر'}")
        return

    if text.startswith("/title"):
        parts = text.split(maxsplit=1)
        if len(parts) < 2: return
        u["title"] = parts[1]
        save_db(db)
        send_message(chat_id, f"👑 لقب: {u['title']}")
        return

    # 💍 marry
    if text.startswith("/marry"):
        parts = text.split()
        target_id = None
        target_name = None

        if len(parts) >= 2 and parts[1].startswith("@"):
            target_name = parts[1].replace("@", "")
            for uid_key, u_data in db["users"].items():
                if u_data.get("name", "").lower() == target_name.lower():
                    target_id = uid_key
                    break
            if not target_id:
                send_message(chat_id, f"❌ کاربر @{target_name} پیدا نشد!")
                return
        elif "reply_to_message" in msg:
            replied = msg["reply_to_message"]
            target_id = str(replied["from"]["id"])
            target_name = replied["from"].get("first_name", "شیر ناشناس")
        else:
            send_message(chat_id, "💍 برای ازدواج:\n▫️ /marry @user\n▫️ یا روی پیام طرف ریپلای کن و /marry بفرست")
            return

        if target_id == str(uid):
            send_message(chat_id, "😂 با خودت که نمی‌تونی ازدواج کنی!")
            return

        u["married_to"] = target_id
        save_db(db)
        send_message(chat_id, f"💍 با {target_name} ازدواج کردی!")
        return

    # 💔 طلاق
    if text.startswith("/divorce"):
        if not u.get("married_to"):
            send_message(chat_id, "💔 تو اصلاً ازدواج نکردی!")
            return
        ex_id = u["married_to"]
        ex = get_user(db, ex_id)
        ex_name = ex.get("name") or "شیر ناشناس"
        u["married_to"] = None
        save_db(db)
        send_message(chat_id, f"💔 از {ex_name} طلاق گرفتی!")
        return

    if text.startswith("/gift"):
        u["gifts"] += 1
        save_db(db)
        send_message(chat_id, f"🎁 گیفت فرستادی! تعداد گیفت‌ها: {u['gifts']}")
        return

    if text.startswith("/home"):
        u["home"] = True
        save_db(db)
        send_message(chat_id, "🏠 خونه شیری آماده شد!")
        return

    if text.startswith("/duel"):
        parts = text.split()
        if len(parts) < 2: return
        target = parts[1].replace("@", "")
        if random.random() < 0.5:
            u["duels_won"] += 1
            u["points"] += 50
            save_db(db)
            send_message(chat_id, f"⚔️ دوئل با {target} رو بردی! +50 🪙")
        else:
            send_message(chat_id, f"⚔️ دوئل با {target} رو باختی!")

# ================== پردازش دکمه ==================
def handle_callback(db, cb):
    uid = cb["from"]["id"]
    chat_id = cb["message"]["chat"]["id"]
    data = cb["data"]

    if ":" in data:
        target_uid = data.split(":")[1]
        if str(uid) != target_uid:
            answer_callback(cb["id"], "⛔ این دکمه مال تو نیست!")
            return
        data = data.split(":")[0]

    answer_callback(cb["id"])

    if data == "roar":
        handle_roar(db, uid, chat_id, chat_id)
    elif data == "profile":
        photo_id = get_user_photo(uid)
        caption = profile_text(db, uid)
        if photo_id:
            send_photo(chat_id, photo_id, caption=caption, reply_markup=main_keyboard(uid))
        else:
            send_message(chat_id, caption, reply_markup=main_keyboard(uid))
    elif data == "daily":
        handle_daily(db, uid, chat_id)
    elif data == "lottery":
        handle_lottery(db, uid, chat_id)
    elif data == "upgrade":
        handle_upgrade_menu(db, uid, chat_id)
    elif data == "do_upgrade":
        handle_upgrade_do(db, uid, chat_id)
    elif data == "back":
        send_message(chat_id, WELCOME, reply_markup=main_keyboard(uid))
    elif data == "top":
        handle_top(db, chat_id)
    elif data == "missions":
        send_message(chat_id, MISSIONS_TEXT)
    elif data == "shop":
        send_message(chat_id, SHOP_TEXT)
    elif data == "bank":
        send_message(chat_id, bank_text(db, uid))
    elif data == "rules":
        send_message(chat_id, RULES)

# ================== حلقه اصلی (GitHub Actions — 5h 50m) ==================
def main():
    db = load_db()
    offset = db.get("last_offset")
    print(f"👑🦁 {BOT_NAME} started...")
    print(f"📊 {len(db['users'])} کاربر، {len(db['groups'])} گروه")

    start = time.time()
    MAX_RUN = 5 * 3600 + 50 * 60   # ۵ ساعت و ۵۰ دقیقه = ۲۱۰۰۰ ثانیه

    while time.time() - start < MAX_RUN:
        try:
            updates = get_updates(offset, timeout=25)
            for upd in updates:
                offset = upd["update_id"] + 1
                db["last_offset"] = offset
                save_db(db)

                if "message" in upd:
                    handle_message(db, upd["message"])
                elif "callback_query" in upd:
                    handle_callback(db, upd["callback_query"])

            time.sleep(1)
        except Exception as e:
            print("Error:", e)
            time.sleep(3)

    save_db(db)
    print("✅ Bot run finished, JSON saved")

if __name__ == "__main__":
    main()
    # Bale = @ShirPBot 
