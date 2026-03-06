"""
WhatsApp Style Clone Bot — Flask Web Application
Upload a WhatsApp chat export, and the bot learns to text like you.
"""

import os
import json
import threading
import time
from flask import Flask, render_template, request, jsonify, session
from werkzeug.utils import secure_filename
from bot_engine import WhatsAppStyleBot

app = Flask(__name__)
app.secret_key = os.urandom(32)
app.config["UPLOAD_FOLDER"] = os.path.join(os.path.dirname(__file__), "uploads")
app.config["DATA_FOLDER"] = os.path.join(os.path.dirname(__file__), "data")
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50MB max upload

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
os.makedirs(app.config["DATA_FOLDER"], exist_ok=True)

# Global bot instance (single-user mode for simplicity)
bot = WhatsAppStyleBot()

# Autonomous mode state
auto_mode = {
    "active": False,
    "queue": [],       # incoming messages waiting for response
    "responses": [],   # auto-generated responses
    "thread": None,
    "delay": 2,        # seconds between checking for new messages
}


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/set-key", methods=["POST"])
def set_api_key():
    data = request.json
    api_key = data.get("api_key", "").strip()
    if not api_key:
        return jsonify({"error": "API key is required"}), 400
    try:
        bot.init_client(api_key)
        return jsonify({"status": "ok"})
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/upload", methods=["POST"])
def upload_chat():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    your_name = request.form.get("your_name", "").strip()

    if not your_name:
        return jsonify({"error": "Your name is required"}), 400

    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    # Read and parse
    try:
        chat_text = file.read().decode("utf-8", errors="ignore")
    except Exception:
        return jsonify({"error": "Could not read file. Make sure it's a text file."}), 400

    other_name = request.form.get("other_name", "").strip() or None

    try:
        result = bot.load_chat(chat_text, your_name, other_name)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    # Save the profile for reuse
    profile = bot.export_profile()
    if profile:
        profile_path = os.path.join(app.config["DATA_FOLDER"], "last_profile.json")
        with open(profile_path, "w") as f:
            json.dump(profile, f)

    style_summary = bot.get_style_summary()

    return jsonify({
        "status": "ok",
        "stats": {
            "participants": result["participants"],
            "your_name": result["your_name"],
            "other_name": result["other_name"],
            "total_messages": result["total_messages"],
            "your_messages": result["your_messages"],
            "conversation_pairs": result["conversation_pairs"],
        },
        "style_summary": style_summary,
    })


@app.route("/api/participants", methods=["POST"])
def get_participants():
    """Pre-parse the file to show participants before full upload."""
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    try:
        chat_text = file.read().decode("utf-8", errors="ignore")
    except Exception:
        return jsonify({"error": "Could not read file"}), 400

    from chat_parser import parse_chat, identify_participants
    messages = parse_chat(chat_text)
    participants = identify_participants(messages)

    return jsonify({"participants": participants, "message_count": len(messages)})


@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.json
    message = data.get("message", "").strip()

    if not message:
        return jsonify({"error": "Message is required"}), 400

    if not bot.is_loaded:
        return jsonify({"error": "No chat loaded. Upload a WhatsApp chat first."}), 400

    if not bot.client:
        return jsonify({"error": "API key not set. Enter your Anthropic API key first."}), 400

    try:
        reply = bot.respond(message)
        return jsonify({"reply": reply, "from": bot.your_name})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/reset", methods=["POST"])
def reset_conversation():
    bot.reset_conversation()
    return jsonify({"status": "ok"})


@app.route("/api/auto/start", methods=["POST"])
def start_auto_mode():
    """Start autonomous mode — bot will auto-respond to queued messages."""
    if not bot.is_loaded:
        return jsonify({"error": "No chat loaded"}), 400
    if not bot.client:
        return jsonify({"error": "API key not set"}), 400

    data = request.json or {}
    auto_mode["delay"] = data.get("delay", 2)
    auto_mode["active"] = True
    auto_mode["responses"] = []

    if auto_mode["thread"] is None or not auto_mode["thread"].is_alive():
        thread = threading.Thread(target=auto_responder, daemon=True)
        auto_mode["thread"] = thread
        thread.start()

    return jsonify({"status": "autonomous mode started"})


@app.route("/api/auto/stop", methods=["POST"])
def stop_auto_mode():
    auto_mode["active"] = False
    return jsonify({"status": "autonomous mode stopped"})


@app.route("/api/auto/send", methods=["POST"])
def auto_send():
    """Queue a message for autonomous processing."""
    data = request.json
    message = data.get("message", "").strip()
    if not message:
        return jsonify({"error": "Message is required"}), 400

    auto_mode["queue"].append({
        "message": message,
        "timestamp": time.time(),
    })
    return jsonify({"status": "queued", "queue_size": len(auto_mode["queue"])})


@app.route("/api/auto/status", methods=["GET"])
def auto_status():
    """Get autonomous mode status and recent responses."""
    new_responses = list(auto_mode["responses"])
    auto_mode["responses"] = []
    return jsonify({
        "active": auto_mode["active"],
        "queue_size": len(auto_mode["queue"]),
        "responses": new_responses,
    })


@app.route("/api/load-profile", methods=["POST"])
def load_profile():
    """Load a previously saved profile."""
    profile_path = os.path.join(app.config["DATA_FOLDER"], "last_profile.json")
    if not os.path.exists(profile_path):
        return jsonify({"error": "No saved profile found"}), 404

    with open(profile_path) as f:
        profile = json.load(f)

    bot.import_profile(profile)
    return jsonify({
        "status": "ok",
        "your_name": profile["your_name"],
        "other_name": profile["other_name"],
    })


def auto_responder():
    """Background thread that processes queued messages autonomously."""
    while auto_mode["active"]:
        if auto_mode["queue"]:
            item = auto_mode["queue"].pop(0)
            try:
                reply = bot.respond(item["message"])
                auto_mode["responses"].append({
                    "incoming": item["message"],
                    "reply": reply,
                    "timestamp": time.time(),
                })
            except Exception as e:
                auto_mode["responses"].append({
                    "incoming": item["message"],
                    "reply": f"[Error: {str(e)}]",
                    "timestamp": time.time(),
                })
        time.sleep(auto_mode["delay"])


if __name__ == "__main__":
    # Check for env var API key on startup
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            bot.init_client()
            print("API key loaded from environment")
        except Exception:
            pass

    # Auto-load last profile if available
    profile_path = os.path.join(app.config["DATA_FOLDER"], "last_profile.json")
    if os.path.exists(profile_path):
        try:
            with open(profile_path) as f:
                profile = json.load(f)
            bot.import_profile(profile)
            print(f"Loaded saved profile: {profile['your_name']} <-> {profile['other_name']}")
        except Exception:
            pass

    print("\n  WhatsApp Style Clone Bot")
    print("  Open http://localhost:5000 in your browser\n")
    app.run(debug=True, host="0.0.0.0", port=5000)
