#!/usr/bin/env python3
# casino_bot.py
# Telegram казино бот с донатом и командой men_stop
# Требует: pip install pyTelegramBotAPI

import telebot
from telebot import types
import sqlite3
import random
import os

# --------- Настройки ----------
BOT_TOKEN = "8182059795:AAG4R3rakLHuw6RNK6EwntU2IKVm_dNttrM"
ADMIN_ID =  819477675        # <-- замените на ваш телеграм ID
START_BALANCE = 1000
MIN_BET = 10
DB_PATH = "casino.db"
# ------------------------------

bot = telebot.TeleBot(BOT_TOKEN)

# ---------- БД ----------
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        balance INTEGER DEFAULT 0
    )
    """)
    c.execute("""
    CREATE TABLE IF NOT EXISTS logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        action TEXT,
        amount INTEGER,
        ts DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)
    c.execute("""
    CREATE TABLE IF NOT EXISTS donations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        amount INTEGER,
        status TEXT DEFAULT 'pending',
        ts DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)
    conn.commit()
    conn.close()

def get_user(user_id, username=None):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT user_id, username, balance FROM users WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    if row:
        conn.close()
        return {"user_id": row[0], "username": row[1], "balance": row[2]}
    # create
    c.execute("INSERT INTO users (user_id, username, balance) VALUES (?, ?, ?)",
              (user_id, username or "", START_BALANCE))
    conn.commit()
    conn.close()
    return {"user_id": user_id, "username": username or "", "balance": START_BALANCE}

def update_balance(user_id, new_balance):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE users SET balance = ? WHERE user_id = ?", (new_balance, user_id))
    conn.commit()
    conn.close()

def add_log(user_id, action, amount=0):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO logs (user_id, action, amount) VALUES (?, ?, ?)", (user_id, action, amount))
    conn.commit()
    conn.close()

def top_players(limit=10):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT user_id, username, balance FROM users ORDER BY balance DESC LIMIT ?", (limit,))
    rows = c.fetchall()
    conn.close()
    return rows

# ---------- Утилиты ----------
def parse_int(x):
    try:
        return int(x)
    except:
        return None

def check_bet(user, bet):
    if bet is None:
        return False, "Ставка должна быть числом."
    if bet < MIN_BET:
        return False, f"Минимальная ставка {MIN_BET} монет."
    if bet > user["balance"]:
        return False, "У тебя недостаточно средств."
    return True, ""

# ---------- Команды ----------
@bot.message_handler(commands=['start'])
def cmd_start(message):
    user = get_user(message.from_user.id, message.from_user.username)
    text = (f"Салам! Ты зарегистрирован.\n"
            f"Твой баланс: {user['balance']} монет.\n\n"
            "Команды:\n"
            "/balance - показать баланс\n"
            "/slots <ставка> - игровой автомат\n"
            "/roulette <ставка> <число 0-36> - рулетка\n"
            "/donate <сумма> - создать заявку на донат\n"
            "/leaderboard - топ игроков\n")
    bot.send_message(message.chat.id, text)

@bot.message_handler(commands=['balance'])
def cmd_balance(message):
    user = get_user(message.from_user.id, message.from_user.username)
    bot.send_message(message.chat.id, f"Твой баланс: {user['balance']} монет.")

@bot.message_handler(commands=['slots'])
def cmd_slots(message):
    args = message.text.split()
    user = get_user(message.from_user.id, message.from_user.username)
    if len(args) < 2:
        bot.reply_to(message, "Напиши: /slots <ставка>")
        return
    bet = parse_int(args[1])
    ok, err = check_bet(user, bet)
    if not ok:
        bot.reply_to(message, err)
        return
    new_balance = user["balance"] - bet
    update_balance(user["user_id"], new_balance)
    add_log(user["user_id"], "slots_bet", bet)
    symbols = ['🍒','⭐','7️⃣','🍋','💎']
    res = [random.choice(symbols) for _ in range(3)]
    text_res = " | ".join(res)
    payout = 0
    if res[0] == res[1] == res[2]:
        payout = bet * 10
        reason = "Три в ряд! x10"
    elif res[0] == res[1] or res[0] == res[2] or res[1] == res[2]:
        payout = bet * 2
        reason = "Две совпали! x2"
    else:
        reason = "Увы, проиграл."
    if payout > 0:
        new_balance += payout
        update_balance(user["user_id"], new_balance)
        add_log(user["user_id"], "slots_win", payout)
    reply = f"🎰 {text_res}\n{reason}\nСтавка: {bet} → Баланс: {new_balance} монет."
    bot.send_message(message.chat.id, reply)

@bot.message_handler(commands=['roulette'])
def cmd_roulette(message):
    args = message.text.split()
    user = get_user(message.from_user.id, message.from_user.username)
    if len(args) < 3:
        bot.reply_to(message, "Напиши: /roulette <ставка> <число 0-36>")
        return
    bet = parse_int(args[1])
    pick = parse_int(args[2])
    if pick is None or pick < 0 or pick > 36:
        bot.reply_to(message, "Число должно быть от 0 до 36.")
        return
    ok, err = check_bet(user, bet)
    if not ok:
        bot.reply_to(message, err)
        return
    new_balance = user["balance"] - bet
    update_balance(user["user_id"], new_balance)
    add_log(user["user_id"], "roulette_bet", bet)
    result = random.randint(0,36)
    reply = f"🛞 Выпало: {result}\n"
    payout = 0
    if result == pick:
        payout = bet * 35
        reply += f"Ты угадал число! Выигрыш: {payout}\n"
    else:
        if (result != 0) and (result % 2 == pick % 2):
            payout = bet * 2
            reply += f"Совпала чет/нечет! Выигрыш: {payout}\n"
        else:
            reply += "К сожалению, проигрыш.\n"
    if payout > 0:
        new_balance += payout
        update_balance(user["user_id"], new_balance)
        add_log(user["user_id"], "roulette_win", payout)
    reply += f"Ставка: {bet} → Баланс: {new_balance} монет."
    bot.send_message(message.chat.id, reply)

@bot.message_handler(commands=['leaderboard'])
def cmd_leaderboard(message):
    rows = top_players(10)
    if not rows:
        bot.send_message(message.chat.id, "Нет игроков.")
        return
    text = "🏆 Топ игроков:\n"
    i = 1
    for r in rows:
        uid, uname, bal = r
        name = uname if uname else str(uid)
        text += f"{i}. {name} — {bal} монет\n"
        i += 1
    bot.send_message(message.chat.id, text)

# ---------- Донат ----------
@bot.message_handler(commands=['donate'])
def cmd_donate(message):
    args = message.text.split()
    user = get_user(message.from_user.id, message.from_user.username)
    if len(args) < 2:
        bot.reply_to(message, "Напиши: /donate <сумма>")
        return
    amount = parse_int(args[1])
    if amount is None or amount <= 0:
        bot.reply_to(message, "Сумма должна быть положительным числом.")
        return
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO donations (user_id, amount) VALUES (?, ?)", (user["user_id"], amount))
    conn.commit()
    conn.close()
    bot.reply_to(message, f"Заявка на донат {amount} монет создана. Ожидаем подтверждения админа.")

# Список донатов для админа
@bot.message_handler(commands=['donate_list'])
def cmd_donate_list(message):
    if message.from_user.id != ADMIN_ID:
        return
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, user_id, amount, status, ts FROM donations WHERE status='pending'")
    rows = c.fetchall()
    conn.close()
    if not rows:
        bot.send_message(message.chat.id, "Нет заявок на донат.")
        return
    text = "📝 Заявки на донат:\n"
    for r in rows:
        text += f"ID: {r[0]}, Пользователь: {r[1]}, Сумма: {r[2]}, Время: {r[4]}\n"
    bot.send_message(message.chat.id, text)

@bot.message_handler(commands=['donate_accept'])
def cmd_donate_accept(message):
    if message.from_user.id != ADMIN_ID:
        return
    args = message.text.split()
    if len(args) < 2:
        bot.reply_to(message, "Использование: /donate_accept <user_id>")
        return
    uid = parse_int(args[1])
    if uid is None:
        return
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, amount FROM donations WHERE user_id=? AND status='pending' ORDER BY ts ASC LIMIT 1", (uid,))
    row = c.fetchone()
    if not row:
        bot.reply_to(message, "Нет pending заявок для этого пользователя.")
        conn.close()
        return
    donation_id, amount = row
    c.execute("UPDATE donations SET status='accepted' WHERE id=?", (donation_id,))
    user = get_user(uid)
    new_bal = user["balance"] + amount
    update_balance(uid, new_bal)
    add_log(uid, "donate_accept", amount)
    conn.commit()
    conn.close()
    bot.send_message(message.chat.id, f"✅ Донат {amount} монет принят для пользователя {uid}")
    bot.send_message(uid, f"🎉 Твой донат {amount} монет подтверждён! Баланс: {new_bal} монет.")

@bot.message_handler(commands=['donate_reject'])
def cmd_donate_reject(message):
    if message.from_user.id != ADMIN_ID:
        return
    args = message.text.split()
    if len(args) < 2:
        bot.reply_to(message, "Использование: /donate_reject <user_id>")
        return
    uid = parse_int(args[1])
    if uid is None:
        return
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, amount FROM donations WHERE user_id=? AND status='pending' ORDER BY ts ASC LIMIT 1", (uid,))
    row = c.fetchone()
    if not row:
        bot.reply_to(message, "Нет pending заявок для этого пользователя.")
        conn.close()
        return
    donation_id, amount = row
    c.execute("UPDATE donations SET status='rejected' WHERE id=?", (donation_id,))
    conn.commit()
    conn.close()
    bot.send_message(message.chat.id, f"❌ Донат {amount} монет отклонён для пользователя {uid}")
    bot.send_message(uid, f"⚠️ Твой донат {amount} монет отклонён админом.")

# Админ: отправить исходник бота
@bot.message_handler(commands=['men_stop'])
def cmd_men_stop(message):
    if message.from_user.id != ADMIN_ID:
        bot.reply_to(message, "Только админ может вызвать эту команду.")
        return
    try:
        source_path = os.path.realpath(__file__)
        with open(source_path, 'rb') as f:
            bot.send_document(message.chat.id, f, caption="Исходник бота (casino_bot.py)")
    except Exception as e:
        bot.reply_to(message, f"Не удалось отправить файл: {e}")

# Фолбэк
@bot.message_handler(func=lambda m: True)
def fallback(message):
    txt = message.text.lower()
    if txt.startswith('мен стоп') or txt.startswith('/мен стоп'):
        return cmd_men_stop(message)
    bot.send_message(message.chat.id, "Неизвестная команда. Воспользуйся /start чтобы увидеть команды.")

# ---------- Запуск ----------
if __name__ == '__main__':
    print("Инициализация БД...")
    init_db()
    print("Бот запущен.")
    bot.infinity_polling()
