import os
import sqlite3
import random
import time
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters

BOT_TOKEN = os.environ.get("BOT_TOKEN")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))

def init_db():
    conn = sqlite3.connect('bot.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users 
                 (user_id INTEGER PRIMARY KEY, role TEXT DEFAULT 'free', 
                  quota INTEGER DEFAULT 5, coins INTEGER DEFAULT 0, total_detect INTEGER DEFAULT 0)''')
    conn.commit()
    conn.close()

init_db()

def get_user(user_id):
    conn = sqlite3.connect('bot.db')
    c = conn.cursor()
    c.execute("SELECT role, quota, coins, total_detect FROM users WHERE user_id=?", (user_id,))
    row = c.fetchone()
    if not row:
        c.execute("INSERT INTO users (user_id) VALUES (?)", (user_id,))
        conn.commit()
        row = ('free', 5, 0, 0)
    conn.close()
    return row

def main_menu():
    keyboard = [
        [InlineKeyboardButton("⏱ Detek", callback_data='detek'), InlineKeyboardButton("⭐ Upgrade", callback_data='upgrade')],
        [InlineKeyboardButton("📈 Status", callback_data='status'), InlineKeyboardButton("🥇 Leaderboard", callback_data='leaderboard')]
    ]
    return InlineKeyboardMarkup(keyboard)

def fake_cek_nomor_wa(nomor):
    time.sleep(1.5)
    if random.random() < 0.85:
        return True, "Siap Digunakan"
    else:
        return False, "Sedang Cooldown / Tidak Terdaftar"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    role, quota, coins, total = get_user(user_id)
    
    text = (f"✦ NL | Detek Whatsapp\n\n"
            f"⚙ Status Akun\n"
            f"├ Nama : {update.effective_user.first_name}\n"
            f"├ Username : @{update.effective_user.username or '-'}\n"
            f"├ ID : {user_id}\n"
            f"├ Total Deteksi : {total} Nomor\n"
            f"├ Level : {role.upper()}\n"
            f"├ Sisa Kuota : {quota}\n\n"
            f"Silakan pilih menu button di bawah ini")
            
    await update.message.reply_text(text, reply_markup=main_menu())

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    role, quota, coins, total = get_user(user_id)
    
    if query.data == 'detek':
        if quota <= 0 and role == 'free':
            await query.edit_message_text(
                "❌ Kuota harian lo habis.\n\n"
                "Silakan beli Paket VIP untuk deteksi tanpa batas!", 
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⭐ Beli VIP", callback_data='upgrade')]])
            )
            return
        await query.edit_message_text("Silakan kirim nomor yang ingin dicek ke chat ini.\n(Bisa langsung banyak, pisahkan dengan enter atau koma):")
        context.user_data['waiting_number'] = True
        
    elif query.data == 'status':
        text = (f"📈 NL | Detek Whatsapp Statistic\n\n"
                f"👤 Your Account\n"
                f"├ Role : {role.upper()}\n"
                f"├ Kuota : {quota}\n"
                f"├ Koin : {coins}\n"
                f"├ Total Detek : {total}\n")
        await query.edit_message_text(text, reply_markup=main_menu())
        
    elif query.data == 'upgrade':
        text = ("✨ Upgrade Role User NL | Detek Whatsapp\n\n"
                "⭐ VIP (Rp 2.000): 50 Nomor/hari + Unlimited\n"
                "🔥 SVIP (Rp 5.000): 100 Nomor/hari + Unlimited\n\n"
                "Silakan transfer ke DANA 08xxxxx, lalu kirim bukti ke Admin.")
        await query.edit_message_text(text, reply_markup=main_menu())
        
    elif query.data == 'leaderboard':
        conn = sqlite3.connect('bot.db')
        c = conn.cursor()
        c.execute("SELECT user_id, total_detect FROM users ORDER BY total_detect DESC LIMIT 5")
        rows = c.fetchall()
        conn.close()
        
        text = "🥇 Leaderboard Deteksi\n\n"
        for i, r in enumerate(rows):
            if r[1] > 0:
                text += f"{i+1}. User {r[0]} — {r[1]} deteksi\n"
            
        await query.edit_message_text(text, reply_markup=main_menu())

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get('waiting_number'):
        return
        
    user_id = update.effective_user.id
    role, quota, coins, total = get_user(user_id)
    text = update.message.text.strip()
    
    if quota <= 0:
        await update.message.reply_text("❌ Kuota habis. Beli VIP dulu.", reply_markup=main_menu())
        return

    nomor = text.split('\n')[0].replace(" ", "") 
    status, pesan = fake_cek_nomor_wa(nomor)
    
    icon = "✅" if status else "❌"
    res = f"{icon} HASIL DETEKSI — NL | Detek Whatsapp\n\n{nomor}\n👍 {pesan}"
    
    conn = sqlite3.connect('bot.db')
    c = conn.cursor()
    c.execute("UPDATE users SET quota = quota - 1, total_detect = total_detect + 1 WHERE user_id=?", (user_id,))
    conn.commit()
    conn.close()
    
    context.user_data['waiting_number'] = False
    await update.message.reply_text(res, reply_markup=main_menu())

async def add_vip(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    
    try:
        target_id = int(context.args[0])
        role = context.args[1]
        quota = int(context.args[2])
        
        conn = sqlite3.connect('bot.db')
        c = conn.cursor()
        c.execute("UPDATE users SET role=?, quota=? WHERE user_id=?", (role, quota, target_id))
        conn.commit()
        conn.close()
        
        await update.message.reply_text(f"✅ User {target_id} diupdate ke {role} dengan kuota {quota}")
    except Exception as e:
        await update.message.reply_text("Format: /addvip <user_id> <vip> <kuota>")

if __name__ == '__main__':
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("addvip", add_vip))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Bot Jalan...")
    app.run_polling()
