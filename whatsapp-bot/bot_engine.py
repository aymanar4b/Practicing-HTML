"""
Bot Engine
Uses Claude API to generate responses that match the user's writing style.
Supports both interactive and autonomous modes.
"""

import os
import json
import anthropic
from chat_parser import (
    parse_chat,
    identify_participants,
    build_conversation_pairs,
    analyze_style,
    generate_style_prompt,
)


class WhatsAppStyleBot:
    def __init__(self):
        self.client = None
        self.system_prompt = None
        self.your_name = None
        self.other_name = None
        self.style = None
        self.conversation_history = []
        self.is_loaded = False

    def init_client(self, api_key=None):
        """Initialize the Anthropic client."""
        key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise ValueError("ANTHROPIC_API_KEY is required. Set it as an environment variable or pass it directly.")
        self.client = anthropic.Anthropic(api_key=key)

    def load_chat(self, chat_text, your_name, other_name=None):
        """Load and analyze a WhatsApp chat export."""
        messages = parse_chat(chat_text)

        if not messages:
            raise ValueError("No messages could be parsed from the chat file. Make sure it's a valid WhatsApp export.")

        participants = identify_participants(messages)

        if your_name not in participants:
            # Try case-insensitive match
            match = [p for p in participants if p.lower() == your_name.lower()]
            if match:
                your_name = match[0]
            else:
                raise ValueError(
                    f"'{your_name}' not found in chat. Participants found: {', '.join(participants)}"
                )

        if other_name is None:
            others = [p for p in participants if p != your_name]
            if len(others) == 1:
                other_name = others[0]
            else:
                raise ValueError(
                    f"Multiple participants found: {', '.join(others)}. Please specify who the other person is."
                )

        self.your_name = your_name
        self.other_name = other_name

        # Analyze style
        self.style = analyze_style(messages, your_name)

        # Build conversation pairs
        pairs = build_conversation_pairs(messages, your_name)

        if not pairs:
            raise ValueError("Could not build conversation pairs. Make sure the chat has back-and-forth messages.")

        # Generate the system prompt
        self.system_prompt = generate_style_prompt(self.style, your_name, other_name, pairs)
        self.conversation_history = []
        self.is_loaded = True

        return {
            "participants": participants,
            "your_name": your_name,
            "other_name": other_name,
            "total_messages": len(messages),
            "your_messages": self.style["total_messages"],
            "conversation_pairs": len(pairs),
            "style": self.style,
        }

    def respond(self, incoming_message):
        """Generate a response to an incoming message in the user's style."""
        if not self.is_loaded:
            raise ValueError("No chat loaded. Upload a chat first.")
        if not self.client:
            raise ValueError("API client not initialized. Set your API key first.")

        self.conversation_history.append({
            "role": "user",
            "content": f"{self.other_name}: {incoming_message}",
        })

        # Keep conversation history manageable
        history_to_send = self.conversation_history[-20:]

        response = self.client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=500,
            system=self.system_prompt,
            messages=history_to_send,
        )

        reply = response.content[0].text

        # Clean up the response — remove any "Name:" prefix the model might add
        if reply.startswith(f"{self.your_name}:"):
            reply = reply[len(f"{self.your_name}:"):].strip()

        self.conversation_history.append({
            "role": "assistant",
            "content": reply,
        })

        return reply

    def reset_conversation(self):
        """Clear conversation history but keep the loaded style."""
        self.conversation_history = []

    def get_style_summary(self):
        """Return a human-readable style summary."""
        if not self.style:
            return None

        s = self.style
        summary = []
        summary.append(f"Analyzed {s['total_messages']} of your messages")
        summary.append(f"Average message: {s['avg_words']} words")

        if s["starts_lowercase_rate"] > 0.5:
            summary.append("You usually type in lowercase")
        if s["emoji_rate"] > 0.3:
            summary.append("You use emojis a lot")
        elif s["emoji_rate"] < 0.05:
            summary.append("You rarely use emojis")
        if s["abbreviation_rate"] > 0.2:
            summary.append("You frequently use abbreviations (lol, tbh, etc.)")
        if s["short_message_rate"] > 0.4:
            summary.append("You tend to send short, quick messages")
        if s["ends_with_period_rate"] < 0.1:
            summary.append("You almost never use periods at the end")
        if s["all_caps_rate"] > 0.05:
            summary.append("You sometimes TYPE IN CAPS")

        return summary

    def export_profile(self):
        """Export the learned profile as JSON for later reuse."""
        if not self.is_loaded:
            return None
        return {
            "your_name": self.your_name,
            "other_name": self.other_name,
            "system_prompt": self.system_prompt,
            "style": {
                k: v for k, v in self.style.items()
                if k not in ("top_words", "top_bigrams")
            },
        }

    def import_profile(self, profile_data):
        """Import a previously exported profile."""
        self.your_name = profile_data["your_name"]
        self.other_name = profile_data["other_name"]
        self.system_prompt = profile_data["system_prompt"]
        self.style = profile_data.get("style", {})
        self.conversation_history = []
        self.is_loaded = True
