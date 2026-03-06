# WhatsApp Style Clone Bot

A bot that learns your exact texting style from WhatsApp chat exports and responds to messages as you would.

## How It Works

1. Export a WhatsApp chat (Settings → Chat → Export Chat → Without Media)
2. Upload the `.txt` file to the bot
3. The bot analyzes your writing style — word choice, punctuation, emoji usage, capitalization, message length, abbreviations, and conversation patterns
4. It uses Claude to generate responses that match your style exactly

## Setup

```bash
cd whatsapp-bot
pip install -r requirements.txt
export ANTHROPIC_API_KEY="sk-ant-..."
python app.py
```

Open http://localhost:5000

## Features

- **Style Analysis** — Learns your punctuation habits, emoji frequency, capitalization patterns, vocabulary, common phrases, and message length
- **Conversation Learning** — Studies how you respond to specific types of messages
- **Autonomous Mode** — Auto-responds to incoming messages with configurable delay
- **Profile Saving** — Save and reload your style profile without re-uploading
- **WhatsApp-style UI** — Dark themed chat interface

## Autonomous Mode

Start auto mode from the sidebar. Messages you send will be queued and the bot responds automatically with a natural delay, simulating real-time conversation.
