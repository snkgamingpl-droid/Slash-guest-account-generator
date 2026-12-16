#!/usr/bin/env python3
"""
Telegram File & Update Distribution Bot for @Slash_account_genrator_bot
Supports both Termux (polling) and Render.com 24/7 cloud hosting (webhook).
"""

import glob
import os
import sys
import threading
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, Update

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPT_FILE = os.path.join(BASE_DIR, "slash.py")
VIDEO_FILE = os.path.join(BASE_DIR, "setup.mp4")

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
if not BOT_TOKEN:
    if sys.stdin.isatty():
        BOT_TOKEN = input("Enter Telegram Bot Token (from @BotFather): ").strip()
    else:
        print("Error: BOT_TOKEN environment variable is required.")
        sys.exit(1)

if not BOT_TOKEN:
    print("Error: BOT_TOKEN is required.")
    sys.exit(1)

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")
CACHED_VIDEO_FILE_ID = None


def _find_video_file():
    if os.path.exists(VIDEO_FILE):
        return VIDEO_FILE
    mp4s = sorted(glob.glob(os.path.join(BASE_DIR, "*.mp4")))
    return mp4s[0] if mp4s else None


def _send_setup_video(chat_id):
    global CACHED_VIDEO_FILE_ID
    try:
        if CACHED_VIDEO_FILE_ID:
            bot.send_video(
                chat_id,
                CACHED_VIDEO_FILE_ID,
                caption="🎥 <b>Termux Setup Tutorial Video</b>",
                timeout=60,
            )
            return

        vpath = _find_video_file()
        if not vpath:
            return

        with open(vpath, "rb") as v:
            msg = bot.send_video(
                chat_id,
                v,
                caption="🎥 <b>Termux Setup Tutorial Video</b>",
                supports_streaming=True,
                timeout=120,
            )
        if msg and getattr(msg, "video", None):
            CACHED_VIDEO_FILE_ID = msg.video.file_id
    except Exception as e:
        print(f"Video send error: {e}")


@bot.message_handler(commands=["start"])
def handle_start(message):
    kb = InlineKeyboardMarkup()
    kb.row(
        InlineKeyboardButton("✅ Yes, Download", callback_data="dl_yes"),
        InlineKeyboardButton("❌ No", callback_data="dl_no"),
    )
    bot.send_message(
        message.chat.id,
        "<b>Welcome to SLASH Bot!</b>\n\n"
        "Kya aap latest <code>slash.py</code> file download karna chahte hain?",
        reply_markup=kb,
    )


@bot.callback_query_handler(func=lambda call: call.data in ("dl_yes", "dl_no"))
def handle_callback(call):
    bot.answer_callback_query(call.id)
    chat_id = call.message.chat.id

    if call.data == "dl_no":
        bot.edit_message_text(
            "Okay! Jab download karna ho tab <code>/start</code> bhej dena.",
            chat_id,
            call.message.message_id,
        )
        return

    if not os.path.exists(SCRIPT_FILE):
        bot.send_message(chat_id, "⚠️ <code>slash.py</code> server par nahi mili.")
        return

    bot.edit_message_text(
        "⏳ Sending latest <code>slash.py</code>...",
        chat_id,
        call.message.message_id,
    )

    with open(SCRIPT_FILE, "rb") as f:
        bot.send_document(chat_id, f, caption="✅ Latest <b>slash.py</b>")

    setup_msg = (
        "<b>Termux Setup (3 Easy Steps):</b>\n\n"
        "<b>1️⃣ Step 1 (1-Time Install):</b>\n"
        "<pre>termux-setup-storage; pkg update -y &amp;&amp; pkg install python tor -y &amp;&amp; pip install requests pysocks pycryptodome urllib3</pre>\n\n"
        "<b>2️⃣ Step 2 (Open Folder):</b>\n"
        "<pre>cd /storage/emulated/0/Download/Telegram/ 2&gt;/dev/null || cd /storage/emulated/0/Download/</pre>\n\n"
        "<b>3️⃣ Step 3 (Run Script):</b>\n"
        "<pre>python slash.py</pre>\n\n"
        "<i>Note: Telegram se slash.py ko Save to Downloads karne ke baad ek-ek karke teeno commands chalayein.</i>"
    )
    bot.send_message(chat_id, setup_msg)

    if CACHED_VIDEO_FILE_ID or _find_video_file():
        threading.Thread(target=_send_setup_video, args=(chat_id,), daemon=True).start()


if __name__ == "__main__":
    port = os.environ.get("PORT", "").strip()
    render_url = os.environ.get("RENDER_EXTERNAL_URL", "").strip().rstrip("/")

    if port and render_url:
        from flask import Flask, request, abort

        app = Flask(__name__)
        webhook_path = f"/{BOT_TOKEN}"
        webhook_url = f"{render_url}{webhook_path}"

        @app.route("/", methods=["GET"])
        def health():
            return "SLASH Bot is running!", 200

        @app.route(webhook_path, methods=["POST"])
        def webhook():
            if request.headers.get("content-type", "").startswith("application/json"):
                json_string = request.get_data().decode("utf-8")
                update = Update.de_json(json_string)
                bot.process_new_updates([update])
                return "", 200
            abort(403)

        bot.remove_webhook()
        bot.set_webhook(url=webhook_url)
        print(f"Cloud Webhook active on port {port}")
        app.run(host="0.0.0.0", port=int(port))
    else:
        bot.remove_webhook()
        print("Bot is running... Press Ctrl+C to stop.")
        bot.infinity_polling(skip_pending=True)
