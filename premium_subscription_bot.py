
# premium_subscription_bot.py
# Install:
# pip install pyTelegramBotAPI qrcode pillow

import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import sqlite3
import threading
import time
from datetime import datetime, timedelta

BOT_TOKEN = "PASTE_BOT_TOKEN"
ADMIN_ID = 123456789
UPI_ID = "yourupi@upi"
CHANNEL_ID = -1001234567890   # private channel id
QR_IMAGE = "upi_qr.png"       # put your QR image in same folder

bot = telebot.TeleBot(BOT_TOKEN)

db = sqlite3.connect("subs.db", check_same_thread=False)
cur = db.cursor()

cur.execute('''
CREATE TABLE IF NOT EXISTS users(
user_id INTEGER PRIMARY KEY,
plan TEXT,
expiry TEXT
)
''')
db.commit()

plans = {
    "7d": {"name":"7 Days", "price":"₹99", "days":7},
    "1m": {"name":"1 Month", "price":"₹199", "days":30}
}

@bot.message_handler(commands=['start'])
def start(m):
    kb = InlineKeyboardMarkup()
    kb.add(InlineKeyboardButton("💎 Premium", callback_data="premium"))
    bot.send_message(m.chat.id, "Welcome", reply_markup=kb)

@bot.callback_query_handler(func=lambda c: c.data=="premium")
def premium(c):
    kb = InlineKeyboardMarkup()
    kb.add(
        InlineKeyboardButton("7 Days ₹99", callback_data="7d"),
        InlineKeyboardButton("1 Month ₹199", callback_data="1m")
    )
    bot.send_message(c.message.chat.id,"Choose plan",reply_markup=kb)

@bot.callback_query_handler(func=lambda c: c.data in plans)
def buy(c):
    p = plans[c.data]
    bot.send_photo(
        c.message.chat.id,
        open(QR_IMAGE,"rb"),
        caption=f'''
Plan: {p["name"]}
Price: {p["price"]}

UPI: {UPI_ID}

Pay and press "I Have Paid"
'''
    )

    kb = InlineKeyboardMarkup()
    kb.add(InlineKeyboardButton("✅ I Have Paid",
                                callback_data=f"paid_{c.data}"))
    bot.send_message(c.message.chat.id,"After payment:",reply_markup=kb)

@bot.callback_query_handler(func=lambda c: c.data.startswith("paid_"))
def paid(c):
    plan = c.data.split("_")[1]

    kb = InlineKeyboardMarkup()
    kb.add(
        InlineKeyboardButton(
            "Approve User",
            callback_data=f"approve_{c.from_user.id}_{plan}"
        )
    )

    bot.send_message(
        ADMIN_ID,
        f"Payment request\nUser: {c.from_user.id}\nPlan:{plan}",
        reply_markup=kb
    )

    bot.send_message(
        c.message.chat.id,
        "Payment request sent to admin."
    )

@bot.callback_query_handler(func=lambda c: c.data.startswith("approve_"))
def approve(c):
    _, uid, plan = c.data.split("_")
    uid = int(uid)

    days = plans[plan]["days"]
    expiry = datetime.now() + timedelta(days=days)

    cur.execute(
        "INSERT OR REPLACE INTO users VALUES(?,?,?)",
        (uid, plan, expiry.strftime("%Y-%m-%d %H:%M:%S"))
    )
    db.commit()

    link = bot.create_chat_invite_link(
        CHANNEL_ID,
        member_limit=1
    )

    bot.send_message(
        uid,
        f"Approved ✅\nJoin: {link.invite_link}\nValid till: {expiry}"
    )

    bot.answer_callback_query(c.id,"Approved")

def expiry_checker():
    while True:
        cur.execute("SELECT user_id, expiry FROM users")
        rows = cur.fetchall()

        now = datetime.now()

        for uid, exp in rows:
            exp_dt = datetime.strptime(exp,"%Y-%m-%d %H:%M:%S")

            if now >= exp_dt:
                try:
                    bot.ban_chat_member(CHANNEL_ID, uid)
                    bot.unban_chat_member(CHANNEL_ID, uid)

                    bot.send_message(
                        uid,
                        "Your subscription is over. Renew to continue."
                    )

                    cur.execute(
                        "DELETE FROM users WHERE user_id=?",
                        (uid,)
                    )
                    db.commit()
                except:
                    pass

        time.sleep(3600)

threading.Thread(target=expiry_checker, daemon=True).start()

print("Bot running")
bot.infinity_polling()
