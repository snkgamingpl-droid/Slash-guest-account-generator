#!/usr/bin/env python3
"""
Telegram File & #!/usr/bin/env python3
"""
Telegram File & Update Distribution Bot for @Slash_account_genrator_bot
Supports both Termux (polling) and Render.com 24/7 cloud hosting (webhook)
with Razorpay dynamic single-use QR (starts at 4 units = ₹1, auto-scaling, no upper cap).
"""

import glob
import math
import os
import sys
import threading
import time
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, Update

try:
    from telebot.types import CopyTextButton
except ImportError:
    CopyTextButton = None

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

# --- Force-Join Channel Setup ---
FORCE_CHANNEL_ID = os.environ.get("FORCE_CHANNEL_ID", "-1005941047766").strip()
FORCE_CHANNEL_URL = os.environ.get(
    "FORCE_CHANNEL_URL",
    "https://t.me/+chR4EBkydXoyYTll",
).strip()

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")
CACHED_VIDEO_FILE_ID = None


def _get_channel_url():
    if FORCE_CHANNEL_URL:
        return FORCE_CHANNEL_URL
    if FORCE_CHANNEL_ID.startswith("@"):
        return f"https://t.me/{FORCE_CHANNEL_ID.lstrip('@')}"
    return ""


def _is_user_joined(user_id):
    if not FORCE_CHANNEL_ID:
        return True
    try:
        member = bot.get_chat_member(FORCE_CHANNEL_ID, user_id)
        return member.status in ("member", "administrator", "creator") or (
            member.status == "restricted" and getattr(member, "is_member", False)
        )
    except Exception as e:
        print(f"Force-join check error (is bot admin in {FORCE_CHANNEL_ID}?): {e}")
        return False


def _send_force_join_message(chat_id, message_id=None):
    kb = InlineKeyboardMarkup()
    channel_url = _get_channel_url()
    if channel_url:
        kb.row(InlineKeyboardButton("📢 Join Channel", url=channel_url))
    kb.row(InlineKeyboardButton("✅ Joined / Verify", callback_data="check_join"))

    text = (
        "🔒 <b>Channel Join Required!</b>\n\n"
        "<code>slash.py</code> file download karne ke liye pehle hamara "
        "channel join karein, phir <b>✅ Joined / Verify</b> par click karein."
    )
    if message_id:
        bot.edit_message_text(text, chat_id, message_id, reply_markup=kb)
    else:
        bot.send_message(chat_id, text, reply_markup=kb)


def _send_download_prompt(chat_id, message_id=None):
    kb = InlineKeyboardMarkup()
    kb.row(
        InlineKeyboardButton("✅ Yes, Download", callback_data="dl_yes"),
        InlineKeyboardButton("❌ No", callback_data="dl_no"),
    )
    text = (
        "<b>Welcome to SLASH Bot!</b>\n\n"
        "Kya aap latest <code>slash.py</code> file download karna chahte hain?"
    )
    if message_id:
        bot.edit_message_text(text, chat_id, message_id, reply_markup=kb)
    else:
        bot.send_message(chat_id, text, reply_markup=kb)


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


def _send_slash_bundle(chat_id, message_id=None):
    if not os.path.exists(SCRIPT_FILE):
        bot.send_message(chat_id, "⚠️ <code>slash.py</code> server par nahi mili.")
        return

    if message_id:
        bot.edit_message_text(
            "⏳ Sending latest <code>slash.py</code>...",
            chat_id,
            message_id,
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
        "<pre># Run script\npython slash.py</pre>\n\n"
        "<i>Note: Telegram se slash.py ko Save to Downloads karne ke baad ek-ek karke teeno commands chalayein.</i>"
    )

    copy_kb = None
    if CopyTextButton is not None:
        try:
            copy_kb = InlineKeyboardMarkup()
            copy_kb.row(
                InlineKeyboardButton(
                    "📋 Copy Step 3 (python slash.py)",
                    copy_text=CopyTextButton(text="python slash.py"),
                )
            )
        except Exception as e:
            print(f"CopyTextButton fallback: {e}")
            copy_kb = None

    bot.send_message(chat_id, setup_msg, reply_markup=copy_kb)

    if CACHED_VIDEO_FILE_ID or _find_video_file():
        threading.Thread(target=_send_setup_video, args=(chat_id,), daemon=True).start()


@bot.message_handler(commands=["start"])
def handle_start(message):
    # Pehle hamesha Join + Verify screen dikhao
    _send_force_join_message(message.chat.id)


@bot.callback_query_handler(func=lambda call: call.data in ("dl_yes", "dl_no", "check_join"))
def handle_callback(call):
    chat_id = call.message.chat.id
    user_id = call.from_user.id

    if call.data == "dl_no":
        bot.answer_callback_query(call.id)
        bot.edit_message_text(
            "Okay! Jab download karna ho tab <code>/start</code> bhej dena.",
            chat_id,
            call.message.message_id,
        )
        return

    if call.data == "check_join":
        if not _is_user_joined(user_id):
            bot.answer_callback_query(
                call.id,
                "❌ Aapne abhi tak channel join nahi kiya! Pehle join karein.",
                show_alert=True,
            )
            return
        bot.answer_callback_query(call.id, "✅ Verified!")
        _send_download_prompt(chat_id, call.message.message_id)
        return

    # dl_yes
    bot.answer_callback_query(call.id)
    if not _is_user_joined(user_id):
        _send_force_join_message(chat_id, call.message.message_id)
        return

    _send_slash_bundle(chat_id, call.message.message_id)


if __name__ == "__main__":
    port = os.environ.get("PORT", "").strip()
    render_url = os.environ.get("RENDER_EXTERNAL_URL", "").strip().rstrip("/")

    if port and render_url:
        import razorpay
        from flask import Flask, request, abort, jsonify

        app = Flask(__name__)
        webhook_path = f"/{BOT_TOKEN}"
        webhook_url = f"{render_url}{webhook_path}"

        RZP_KEY_ID = os.environ.get("RAZORPAY_KEY_ID", "").strip()
        RZP_KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET", "").strip()
        RZP_WEBHOOK_SECRET = os.environ.get("RAZORPAY_WEBHOOK_SECRET", "").strip()

        rzp_client = (
            razorpay.Client(auth=(RZP_KEY_ID, RZP_KEY_SECRET))
            if (RZP_KEY_ID and RZP_KEY_SECRET)
            else None
        )
        verified_qrs = set()
        qr_lock = threading.Lock()
        UNITS_PER_RUPEE = 4  # Starts at 4 units = ₹1, auto-scales upward with no upper cap

        def calculate_amount_rs(qty):
            """Starts at 4 units = ₹1 and auto-scales upward with no upper limit."""
            return math.ceil(qty / UNITS_PER_RUPEE)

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

        @app.route("/create-qr", methods=["POST"])
        def create_qr():
            if rzp_client is None:
                return jsonify({"error": "Razorpay keys not configured on Render"}), 503

            data = request.get_json(silent=True) or {}
            try:
                qty = int(data.get("qty", UNITS_PER_RUPEE))
                if qty < UNITS_PER_RUPEE:
                    raise ValueError()
            except (TypeError, ValueError):
                return jsonify({
                    "error": f"Minimum qty is {UNITS_PER_RUPEE} units (Rs 1)"
                }), 400

            amount_rs = calculate_amount_rs(qty)
            billable_units = amount_rs * UNITS_PER_RUPEE
            try:
                qr = rzp_client.qrcode.create({
                    "type": "upi_qr",
                    "name": "SLASH Digital",
                    "usage": "single_use",
                    "fixed_amount": True,
                    "payment_amount": amount_rs * 100,  # paise
                    "description": f"{qty} units (Rs {amount_rs})",
                    "close_by": int(time.time()) + 600,
                })
                return jsonify({
                    "qr_id": qr["id"],
                    "qty": qty,
                    "billable_units": billable_units,
                    "amount": amount_rs,
                    "image_url": qr["image_url"],
                    "status": qr["status"],
                }), 200
            except Exception as e:
                return jsonify({"error": str(e)}), 500

        @app.route("/check-payment/<qr_id>", methods=["GET"])
        def check_payment(qr_id):
            if rzp_client is None:
                return jsonify({"error": "Razorpay keys not configured on Render"}), 503
            with qr_lock:
                if qr_id in verified_qrs:
                    return jsonify({"qr_id": qr_id, "paid": True}), 200
            try:
                qr = rzp_client.qrcode.fetch(qr_id)
                paid = qr.get("payments_count_received", 0) > 0
                if paid:
                    with qr_lock:
                        verified_qrs.add(qr_id)
                return jsonify({
                    "qr_id": qr_id,
                    "paid": paid,
                    "amount_received": qr.get("payments_amount_received", 0) / 100,
                }), 200
            except Exception as e:
                return jsonify({"error": str(e)}), 500

        @app.route("/razorpay-webhook", methods=["POST"])
        def razorpay_webhook():
            if rzp_client is None or not RZP_WEBHOOK_SECRET:
                return jsonify({"error": "Webhook secret not configured"}), 503
            body = request.get_data(as_text=True)
            sig = request.headers.get("X-Razorpay-Signature", "")
            try:
                rzp_client.utility.verify_webhook_signature(
                    body, sig, RZP_WEBHOOK_SECRET
                )
            except razorpay.errors.SignatureVerificationError:
                return jsonify({"error": "Invalid signature"}), 400

            event = request.get_json(silent=True) or {}
            if event.get("event") == "qr_code.credited":
                qr_id = event["payload"]["qr_code"]["entity"]["id"]
                with qr_lock:
                    verified_qrs.add(qr_id)
            return jsonify({"ok": True}), 200

        bot.remove_webhook()
        bot.set_webhook(url=webhook_url)
        print(f"Cloud Webhook active on port {port}")
        app.run(host="0.0.0.0", port=int(port))
    else:
        bot.remove_webhook()
        print("Bot is running... Press Ctrl+C to stop.")
        bot.infinity_polling(skip_pending=True) Distribution Bot for @Slash_account_genrator_bot
Supports both Termux (polling) and Render.com 24/7 cloud hosting (webhook).
"""

import glob
import os
import sys
import threading
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, Update

try:
    from telebot.types import CopyTextButton
except ImportError:
    CopyTextButton = None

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

# --- Force-Join Channel Setup ---
FORCE_CHANNEL_ID = os.environ.get("FORCE_CHANNEL_ID", "-1005941047766").strip()
FORCE_CHANNEL_URL = os.environ.get(
    "FORCE_CHANNEL_URL",
    "https://t.me/+chR4EBkydXoyYTll",
).strip()

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")
CACHED_VIDEO_FILE_ID = None


def _get_channel_url():
    if FORCE_CHANNEL_URL:
        return FORCE_CHANNEL_URL
    if FORCE_CHANNEL_ID.startswith("@"):
        return f"https://t.me/{FORCE_CHANNEL_ID.lstrip('@')}"
    return ""


def _is_user_joined(user_id):
    if not FORCE_CHANNEL_ID:
        return True
    try:
        member = bot.get_chat_member(FORCE_CHANNEL_ID, user_id)
        return member.status in ("member", "administrator", "creator") or (
            member.status == "restricted" and getattr(member, "is_member", False)
        )
    except Exception as e:
        print(f"Force-join check error (is bot admin in {FORCE_CHANNEL_ID}?): {e}")
        return False


def _send_force_join_message(chat_id, message_id=None):
    kb = InlineKeyboardMarkup()
    channel_url = _get_channel_url()
    if channel_url:
        kb.row(InlineKeyboardButton("📢 Join Channel", url=channel_url))
    kb.row(InlineKeyboardButton("✅ Joined / Verify", callback_data="check_join"))

    text = (
        "🔒 <b>Channel Join Required!</b>\n\n"
        "<code>slash.py</code> file download karne ke liye pehle hamara "
        "channel join karein, phir <b>✅ Joined / Verify</b> par click karein."
    )
    if message_id:
        bot.edit_message_text(text, chat_id, message_id, reply_markup=kb)
    else:
        bot.send_message(chat_id, text, reply_markup=kb)


def _send_download_prompt(chat_id, message_id=None):
    kb = InlineKeyboardMarkup()
    kb.row(
        InlineKeyboardButton("✅ Yes, Download", callback_data="dl_yes"),
        InlineKeyboardButton("❌ No", callback_data="dl_no"),
    )
    text = (
        "<b>Welcome to SLASH Bot!</b>\n\n"
        "Kya aap latest <code>slash.py</code> file download karna chahte hain?"
    )
    if message_id:
        bot.edit_message_text(text, chat_id, message_id, reply_markup=kb)
    else:
        bot.send_message(chat_id, text, reply_markup=kb)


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


def _send_slash_bundle(chat_id, message_id=None):
    if not os.path.exists(SCRIPT_FILE):
        bot.send_message(chat_id, "⚠️ <code>slash.py</code> server par nahi mili.")
        return

    if message_id:
        bot.edit_message_text(
            "⏳ Sending latest <code>slash.py</code>...",
            chat_id,
            message_id,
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
        "<pre># Run script\npython slash.py</pre>\n\n"
        "<i>Note: Telegram se slash.py ko Save to Downloads karne ke baad ek-ek karke teeno commands chalayein.</i>"
    )

    copy_kb = None
    if CopyTextButton is not None:
        try:
            copy_kb = InlineKeyboardMarkup()
            copy_kb.row(
                InlineKeyboardButton(
                    "📋 Copy Step 3 (python slash.py)",
                    copy_text=CopyTextButton(text="python slash.py"),
                )
            )
        except Exception as e:
            print(f"CopyTextButton fallback: {e}")
            copy_kb = None

    bot.send_message(chat_id, setup_msg, reply_markup=copy_kb)

    if CACHED_VIDEO_FILE_ID or _find_video_file():
        threading.Thread(target=_send_setup_video, args=(chat_id,), daemon=True).start()


@bot.message_handler(commands=["start"])
def handle_start(message):
    # Pehle hamesha Join + Verify screen dikhao
    _send_force_join_message(message.chat.id)


@bot.callback_query_handler(func=lambda call: call.data in ("dl_yes", "dl_no", "check_join"))
def handle_callback(call):
    chat_id = call.message.chat.id
    user_id = call.from_user.id

    if call.data == "dl_no":
        bot.answer_callback_query(call.id)
        bot.edit_message_text(
            "Okay! Jab download karna ho tab <code>/start</code> bhej dena.",
            chat_id,
            call.message.message_id,
        )
        return

    if call.data == "check_join":
        if not _is_user_joined(user_id):
            bot.answer_callback_query(
                call.id,
                "❌ Aapne abhi tak channel join nahi kiya! Pehle join karein.",
                show_alert=True,
            )
            return
        bot.answer_callback_query(call.id, "✅ Verified!")
        _send_download_prompt(chat_id, call.message.message_id)
        return

    # dl_yes
    bot.answer_callback_query(call.id)
    if not _is_user_joined(user_id):
        _send_force_join_message(chat_id, call.message.message_id)
        return

    _send_slash_bundle(chat_id, call.message.message_id)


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
