import os
import json
import time
import requests
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

# ==================== CONFIG ====================
BOT_TOKEN = os.environ.get("9015601942:AAGoFmsIbguEOJ4H-oGsGNX4fOpb3xpaAks", "यहाँ_अपना_टोकन_डालें") 
CHAT_ID = os.environ.get("8775716927", "यहाँ_अपनी_चैट_आईडी_डालें")
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"

# आपका Render का URL
RENDER_URL = "https://ev-fees.onrender.com" 

# ==================== WEBHOOK SETUP (इसे ऊपर ले आए हैं) ====================
def setup_webhook():
    """Render स्टार्ट होते ही टेलीग्राम को वेबहुक सेट करने का अनुरोध भेजता है"""
    webhook_url = f"{RENDER_URL}/webhook/{BOT_TOKEN}"
    try:
        res = requests.get(f"{TELEGRAM_API}/setWebhook?url={webhook_url}", timeout=10)
        print("Webhook Setup:", res.json())
    except Exception as e:
        print("Webhook error:", e)

# सर्वर स्टार्ट होते ही वेबहुक सेट करें
setup_webhook()

# ==================== DATABASE (JSON फाइल) ====================
DB_FILE = "students.json"

def load_db():
    if not os.path.exists(DB_FILE):
        data = {
            "year1": [
                {"code": "EV101", "fee": 3000},
                {"code": "EV102", "fee": 3000},
                {"code": "EV110", "fee": 3000}
            ],
            "year2": [
                {"code": "Sandesh Sharma", "fee": 3000},
                {"code": "Pankaj Kushwaha", "fee": 3000},
                {"code": "Satyparkash", "fee": 3000},
                {"code": "Chandan Vishwakarma", "fee": 3000},
                {"code": "Bipin Kushwaha", "fee": 3000}
            ],
            "pending": {}
        }
        save_db(data)
        return data
    with open(DB_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_db(data):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

# ==================== ROUTES ====================
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/students")
def get_students():
    db = load_db()
    return jsonify({"year1": db["year1"], "year2": db["year2"]})

# ---------- ADD STUDENT ----------
@app.route("/api/add-student", methods=["POST"])
def add_student():
    data = request.json
    name = data.get("name", "").strip()
    fee = data.get("fee")
    year = data.get("year")

    if not name or not fee or year not in (1, 2):
        return jsonify({"error": "Invalid data"}), 400

    db = load_db()
    student_id = str(int(time.time() * 1000))
    db["pending"][student_id] = {"name": name, "fee": fee, "year": year}
    save_db(db)

    msg = (
        f"<b>📥 New Student Approval Request</b>\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"<b>Name:</b> {name}\n"
        f"<b>Fee:</b> ₹{fee}\n"
        f"<b>Year:</b> {'1st Year' if year == 1 else '2nd Year'}\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"Approve or Reject?"
    )
    keyboard = {
        "inline_keyboard": [[
            {"text": "✅ Approve", "callback_data": f"approve_{student_id}"},
            {"text": "❌ Reject", "callback_data": f"reject_{student_id}"}
        ]]
    }

    try:
        requests.post(f"{TELEGRAM_API}/sendMessage", json={
            "chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML", "reply_markup": keyboard
        }, timeout=10)
    except Exception as e:
        print("Telegram send error:", e)

    return jsonify({"success": True, "id": student_id})

# ---------- DELETE REQUEST ----------
@app.route("/api/request-delete", methods=["POST"])
def request_delete():
    data = request.json
    year = data.get("year")
    code = data.get("code")
    fee = data.get("fee")

    if year not in (1, 2) or not code:
        return jsonify({"error": "Invalid data"}), 400

    db = load_db()
    student_id = str(int(time.time() * 1000))
    db["pending"][student_id] = {
        "action": "delete",
        "year": year,
        "code": code,
        "fee": fee
    }
    save_db(db)

    msg = (
        f"<b>🗑️ Delete Student Request</b>\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"<b>Name:</b> {code}\n"
        f"<b>Fee:</b> ₹{fee}\n"
        f"<b>Year:</b> {'1st Year' if year == 1 else '2nd Year'}\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"Approve to <b>DELETE</b> this student?"
    )
    keyboard = {
        "inline_keyboard": [[
            {"text": "✅ Approve Delete", "callback_data": f"delapprove_{student_id}"},
            {"text": "❌ Reject", "callback_data": f"delreject_{student_id}"}
        ]]
    }

    try:
        requests.post(f"{TELEGRAM_API}/sendMessage", json={
            "chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML", "reply_markup": keyboard
        }, timeout=10)
    except Exception as e:
        print("Telegram send error:", e)

    return jsonify({"success": True, "id": student_id})

# ==================== WEBHOOK ====================
@app.route(f"/webhook/{BOT_TOKEN}", methods=["POST"])
def webhook():
    update = request.get_json()
    if "callback_query" in update:
        handle_callback(update["callback_query"])
    return "OK", 200

# ==================== TELEGRAM BUTTON HANDLER ====================
def handle_callback(cb):
    data = cb.get("data", "")
    cb_id = cb["id"]
    message = cb["message"]
    chat_id = message["chat"]["id"]
    message_id = message["message_id"]

    if "_" not in data:
        return

    action, student_id = data.split("_", 1)
    db = load_db()
    student = db["pending"].get(student_id)

    if not student:
        requests.post(f"{TELEGRAM_API}/answerCallbackQuery",
                      json={"callback_query_id": cb_id, "text": "⚠️ Already processed!"})
        return

    # ---------- DELETE ACTION ----------
    if student.get("action") == "delete":
        if action == "delapprove":
            year_key = "year1" if student["year"] == 1 else "year2"
            students = db[year_key]
            removed = False
            for i, s in enumerate(students):
                if s["code"] == student["code"] and s["fee"] == student["fee"]:
                    del students[i]
                    removed = True
                    break
            status_text = "✅ DELETED" if removed else "⚠️ NOT FOUND"
            answer_text = "✅ Student deleted!" if removed else "⚠️ Student not found"
        else:
            status_text = "❌ DELETE REJECTED"
            answer_text = "❌ Delete cancelled!"

        del db["pending"][student_id]
        save_db(db)
        requests.post(f"{TELEGRAM_API}/answerCallbackQuery",
                      json={"callback_query_id": cb_id, "text": answer_text})
        requests.post(f"{TELEGRAM_API}/editMessageText", json={
            "chat_id": chat_id, "message_id": message_id,
            "text": f"<b>{status_text}</b>\n━━━━━━━━━━━━━━━━\n<b>Name:</b> {student['code']}\n<b>Fee:</b> ₹{student['fee']}\n<b>Year:</b> {'1st' if student['year'] == 1 else '2nd'}",
            "parse_mode": "HTML"
        })
        return

    # ---------- ADD ACTION ----------
    if action == "approve":
        if student["year"] == 1:
            db["year1"].append({"code": student["name"], "fee": student["fee"]})
        else:
            db["year2"].append({"code": student["name"], "fee": student["fee"]})
        status_text = "✅ APPROVED"
        answer_text = "✅ Approved!"
    else:
        status_text = "❌ REJECTED"
        answer_text = "❌ Rejected!"

    del db["pending"][student_id]
    save_db(db)

    requests.post(f"{TELEGRAM_API}/answerCallbackQuery",
                  json={"callback_query_id": cb_id, "text": answer_text})
    requests.post(f"{TELEGRAM_API}/editMessageText", json={
        "chat_id": chat_id, "message_id": message_id,
        "text": f"<b>{status_text}</b>\n━━━━━━━━━━━━━━━━\n<b>Name:</b> {student['name']}\n<b>Fee:</b> ₹{student['fee']}\n<b>Year:</b> {'1st' if student['year'] == 1 else '2nd'}",
        "parse_mode": "HTML"
    })

# ==================== START ====================
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
