import requests
import time
import sqlite3
import random

# =========================
# TOKEN
# =========================
TOKEN = "8822784443:AAE6utzcx8XRWSbtpSzDQgQppTqRZV8TxNM"
URL = f"https://api.telegram.org/bot{TOKEN}"

# =========================
# DATABASE
# =========================
db = sqlite3.connect("users.db", check_same_thread=False)
cursor = db.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER,
    first_name TEXT,
    username TEXT,
    coins INTEGER,
    xp INTEGER,
    level INTEGER,
    last_dice REAL DEFAULT 0,
    last_guess REAL DEFAULT 0
)
""")

db.commit()

# =========================
# ADD USER
# =========================
def add_user(user_id, first_name, username):
    cursor.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    user = cursor.fetchone()

    if user is None:
        cursor.execute("""
        INSERT INTO users VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            first_name,
            username,
            100,
            0,
            1,
            0,
            0
        ))
        db.commit()

# =========================
# ADD XP + LEVEL
# =========================
def add_xp(user_id, amount):
    cursor.execute("SELECT xp, level FROM users WHERE user_id=?", (user_id,))
    user = cursor.fetchone()

    if not user:
        return

    xp = user[0] + amount
    level = user[1]

    if xp >= level * 100:
        xp = 0
        level += 1

    cursor.execute("""
    UPDATE users SET xp=?, level=? WHERE user_id=?
    """, (xp, level, user_id))

    db.commit()

# =========================
# PROFILE
# =========================
def get_profile(user_id):
    cursor.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    user = cursor.fetchone()

    if not user:
        return "❌ کاربر پیدا نشد"

    return f"""
👤 پروفایل

🆔 ID: {user[0]}
📛 Name: {user[1]}
🔗 @{user[2]}

💰 Coins: {user[3]}
⚡ XP: {user[4]}
⭐ Level: {user[5]}
"""

# =========================
# SEND MESSAGE
# =========================
def send(chat_id, text, keyboard=None):
    data = {
        "chat_id": chat_id,
        "text": text
    }

    if keyboard:
        data["reply_markup"] = keyboard

    requests.post(f"{URL}/sendMessage", json=data)

# =========================
# CALLBACK ANSWER
# =========================
def answer_callback(callback_id):
    requests.post(f"{URL}/answerCallbackQuery", json={
        "callback_query_id": callback_id
    })

# =========================
# BUTTONS
# =========================
def buttons():
    return {
        "inline_keyboard": [
            [{"text": "👤 پروفایل", "callback_data": "profile"}],
            [{"text": "⚡ XP رایگان", "callback_data": "xp"}],
            [{"text": "🎲 تاس", "callback_data": "dice"}],
            [{"text": "🎯 حدس عدد", "callback_data": "guess"}],
            [{"text": "⏰ ساعت", "callback_data": "time"}],
            [{"text": "😎 سازنده", "callback_data": "dev"}]
        ]
    }

# =========================
# DICE GAME
# =========================
def dice_game(user_id, chat_id):
    cursor.execute("SELECT coins, xp, level, last_dice FROM users WHERE user_id=?", (user_id,))
    user = cursor.fetchone()

    if not user:
        return

    now = time.time()

    if now - user[3] < 10:
        send(chat_id, "⏳ صبر کن (cooldown)")
        return

    dice = random.randint(1, 6)

    coins, xp = user[0], user[1]

    if dice == 6:
        c, x = 50, 20
        msg = "🎉 شاهکار!"
    elif dice >= 4:
        c, x = 20, 10
        msg = "👍 خوبه"
    else:
        c, x = 5, 2
        msg = "🙂 معمولی"

    coins += c
    xp += x

    cursor.execute("""
    UPDATE users SET coins=?, xp=?, last_dice=? WHERE user_id=?
    """, (coins, xp, now, user_id))

    db.commit()

    send(chat_id, f"{msg}\n🎲 {dice}\n💰 +{c} | ⚡ +{x}")

# =========================
# GUESS GAME
# =========================
def guess_game(user_id, chat_id):
    cursor.execute("SELECT coins, xp, last_guess FROM users WHERE user_id=?", (user_id,))
    user = cursor.fetchone()

    if not user:
        return

    now = time.time()

    if now - user[2] < 15:
        send(chat_id, "⏳ cooldown داری")
        return

    secret = random.randint(1, 10)

    coins, xp = user[0], user[1]

    c, x = 0, 0

    if secret in [4,5]:
        c, x = 70, 30
        msg = "🔥 درست!"
    elif abs(secret - 5) <= 2:
        c, x = 20, 10
        msg = "😏 نزدیک"
    else:
        c, x = 5, 3
        msg = "❌ اشتباه"

    coins += c
    xp += x

    cursor.execute("""
    UPDATE users SET coins=?, xp=?, last_guess=? WHERE user_id=?
    """, (coins, xp, now, user_id))

    db.commit()

    send(chat_id, f"{msg}\n🎯 عدد: {secret}\n💰 +{c} | ⚡ +{x}")

# =========================
# GET UPDATES
# =========================
def get_updates(offset=None):
    return requests.get(
        f"{URL}/getUpdates",
        params={"timeout": 20, "offset": offset}
    ).json()

# =========================
# BOT LOOP
# =========================
print("🤖 BOT STARTED")

offset = None

while True:
    updates = get_updates(offset)

    for update in updates["result"]:
        offset = update["update_id"] + 1

        # MESSAGE
        if "message" in update:
            msg = update["message"]

            chat_id = msg["chat"]["id"]
            text = msg.get("text", "")
            user_id = msg["from"]["id"]
            first_name = msg["from"]["first_name"]
            username = msg["from"].get("username", "none")

            add_user(user_id, first_name, username)

            if text == "/start":
                add_xp(user_id, 5)

                send(chat_id, f"سلام {first_name} 👋", buttons())

            elif text == "/dice":
                dice_game(user_id, chat_id)

            elif text == "/guess":
                send(chat_id, "مثال: /guess 5")

            elif text.startswith("/guess"):
                try:
                    guess = int(text.split()[1])
                    guess_game(user_id, chat_id)
                except:
                    send(chat_id, "❌ مثال درست: /guess 5")

        # CALLBACK
        if "callback_query" in update:
            cb = update["callback_query"]
            data = cb["data"]
            chat_id = cb["message"]["chat"]["id"]
            user_id = cb["from"]["id"]

            answer_callback(cb["id"])

            if data == "profile":
                send(chat_id, get_profile(user_id))

            elif data == "xp":
                add_xp(user_id, 10)
                send(chat_id, "⚡ +10 XP")

            elif data == "dice":
                dice_game(user_id, chat_id)

            elif data == "guess":
                send(chat_id, "🎯 /guess عدد بین 1 تا 10")

            elif data == "time":
                send(chat_id, f"⏰ {time.strftime('%H:%M:%S')}")

            elif data == "dev":
                send(chat_id, "😎 Python Bot Developer")
