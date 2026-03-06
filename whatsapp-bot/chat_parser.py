"""
WhatsApp Chat Parser
Parses exported WhatsApp .txt chat files and extracts structured messages.
Handles multiple WhatsApp export formats across platforms.
"""

import re
from datetime import datetime
from collections import defaultdict


# Common WhatsApp export timestamp patterns
TIMESTAMP_PATTERNS = [
    # [DD/MM/YYYY, HH:MM:SS] Name: msg
    r"\[(\d{1,2}/\d{1,2}/\d{2,4}),?\s+(\d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?)\]\s+(.+?):\s+(.*)",
    # DD/MM/YYYY, HH:MM - Name: msg
    r"(\d{1,2}/\d{1,2}/\d{2,4}),?\s+(\d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?)\s*[-–]\s+(.+?):\s+(.*)",
    # MM/DD/YY, HH:MM AM/PM - Name: msg
    r"(\d{1,2}/\d{1,2}/\d{2,4}),?\s+(\d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?)\s*[-–]\s+(.+?):\s+(.*)",
]

SYSTEM_MESSAGES = [
    "messages and calls are end-to-end encrypted",
    "created group",
    "added you",
    "changed the subject",
    "changed this group",
    "changed the group",
    "left",
    "removed",
    "joined using",
    "security code changed",
    "disappeared",
    "message was deleted",
    "you deleted this message",
    "this message was deleted",
    "waiting for this message",
    "<media omitted>",
    "image omitted",
    "video omitted",
    "audio omitted",
    "sticker omitted",
    "gif omitted",
    "document omitted",
    "contact card omitted",
    "location:",
    "live location",
]


def is_system_message(text):
    text_lower = text.lower().strip()
    return any(marker in text_lower for marker in SYSTEM_MESSAGES)


def parse_timestamp(date_str, time_str):
    date_str = date_str.strip()
    time_str = time_str.strip()
    combined = f"{date_str} {time_str}"

    formats = [
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%d/%m/%y %H:%M:%S",
        "%d/%m/%y %H:%M",
        "%m/%d/%Y %H:%M:%S",
        "%m/%d/%Y %H:%M",
        "%m/%d/%y %H:%M:%S",
        "%m/%d/%y %H:%M",
        "%d/%m/%Y %I:%M %p",
        "%d/%m/%y %I:%M %p",
        "%m/%d/%Y %I:%M %p",
        "%m/%d/%y %I:%M %p",
        "%d/%m/%Y %I:%M:%S %p",
        "%m/%d/%y %I:%M:%S %p",
    ]

    for fmt in formats:
        try:
            return datetime.strptime(combined, fmt)
        except ValueError:
            continue
    return None


def parse_chat(text):
    """Parse a WhatsApp exported chat text into structured messages."""
    messages = []
    current_message = None

    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue

        matched = False
        for pattern in TIMESTAMP_PATTERNS:
            match = re.match(pattern, line)
            if match:
                if current_message and not is_system_message(current_message["text"]):
                    messages.append(current_message)

                date_str, time_str, sender, text_content = match.groups()
                timestamp = parse_timestamp(date_str, time_str)

                current_message = {
                    "timestamp": timestamp,
                    "sender": sender.strip(),
                    "text": text_content.strip(),
                }
                matched = True
                break

        if not matched and current_message:
            # Continuation of previous message (multiline)
            current_message["text"] += "\n" + line

    # Don't forget the last message
    if current_message and not is_system_message(current_message["text"]):
        messages.append(current_message)

    return messages


def identify_participants(messages):
    """Identify all unique participants in the chat."""
    participants = set()
    for msg in messages:
        participants.add(msg["sender"])
    return sorted(list(participants))


def build_conversation_pairs(messages, your_name):
    """
    Build conversation pairs: what the other person said -> how you responded.
    Groups consecutive messages and pairs them as (their_messages, your_responses).
    """
    pairs = []
    i = 0

    while i < len(messages):
        # Find a block of messages from the other person
        other_msgs = []
        while i < len(messages) and messages[i]["sender"] != your_name:
            other_msgs.append(messages[i])
            i += 1

        # Find your response block
        your_msgs = []
        while i < len(messages) and messages[i]["sender"] == your_name:
            your_msgs.append(messages[i])
            i += 1

        if other_msgs and your_msgs:
            pairs.append({
                "incoming": "\n".join(m["text"] for m in other_msgs),
                "response": "\n".join(m["text"] for m in your_msgs),
                "timestamp": other_msgs[0]["timestamp"],
            })

    return pairs


def analyze_style(messages, your_name):
    """Analyze the user's writing style from their messages."""
    your_messages = [m for m in messages if m["sender"] == your_name]

    if not your_messages:
        return {}

    texts = [m["text"] for m in your_messages]

    # Average message length
    avg_length = sum(len(t) for t in texts) / len(texts)

    # Common words/phrases
    word_freq = defaultdict(int)
    for t in texts:
        for word in t.lower().split():
            word_freq[word] += 1

    # Emoji usage
    emoji_pattern = re.compile(
        "["
        "\U0001F600-\U0001F64F"
        "\U0001F300-\U0001F5FF"
        "\U0001F680-\U0001F6FF"
        "\U0001F1E0-\U0001F1FF"
        "\U00002702-\U000027B0"
        "\U000024C2-\U0001F251"
        "]+",
        flags=re.UNICODE,
    )
    emoji_count = sum(len(emoji_pattern.findall(t)) for t in texts)
    emoji_rate = emoji_count / len(texts)

    # Punctuation habits
    ends_with_period = sum(1 for t in texts if t.rstrip().endswith(".")) / len(texts)
    ends_with_excl = sum(1 for t in texts if t.rstrip().endswith("!")) / len(texts)
    ends_with_question = sum(1 for t in texts if t.rstrip().endswith("?")) / len(texts)
    uses_caps = sum(1 for t in texts if t == t.upper() and len(t) > 1) / len(texts)

    # Message timing patterns
    short_msgs = sum(1 for t in texts if len(t.split()) <= 3) / len(texts)
    long_msgs = sum(1 for t in texts if len(t.split()) > 15) / len(texts)

    # Common phrases (2-grams)
    bigrams = defaultdict(int)
    for t in texts:
        words = t.lower().split()
        for j in range(len(words) - 1):
            bigram = f"{words[j]} {words[j+1]}"
            bigrams[bigram] += 1

    top_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:30]
    top_bigrams = sorted(bigrams.items(), key=lambda x: x[1], reverse=True)[:20]

    # Detect language patterns
    starts_lowercase = sum(1 for t in texts if t and t[0].islower()) / len(texts)
    uses_abbreviations = sum(
        1 for t in texts if any(
            abbr in t.lower()
            for abbr in ["lol", "lmao", "brb", "omg", "tbh", "ngl", "imo", "idk", "wbu", "hbu", "smh", "fr", "nvm"]
        )
    ) / len(texts)

    return {
        "total_messages": len(your_messages),
        "avg_length_chars": round(avg_length, 1),
        "avg_words": round(sum(len(t.split()) for t in texts) / len(texts), 1),
        "emoji_rate": round(emoji_rate, 3),
        "ends_with_period_rate": round(ends_with_period, 3),
        "ends_with_exclamation_rate": round(ends_with_excl, 3),
        "ends_with_question_rate": round(ends_with_question, 3),
        "all_caps_rate": round(uses_caps, 3),
        "short_message_rate": round(short_msgs, 3),
        "long_message_rate": round(long_msgs, 3),
        "starts_lowercase_rate": round(starts_lowercase, 3),
        "abbreviation_rate": round(uses_abbreviations, 3),
        "top_words": top_words,
        "top_bigrams": top_bigrams,
    }


def generate_style_prompt(style, your_name, other_name, sample_pairs):
    """Generate a system prompt that captures the user's writing style."""
    prompt_parts = [
        f"You are impersonating {your_name} in a WhatsApp conversation with {other_name}.",
        f"You must write EXACTLY like {your_name} does. Here is a detailed analysis of their texting style:\n",
    ]

    # Style characteristics
    prompt_parts.append("## Writing Style Profile")
    prompt_parts.append(f"- Average message length: {style['avg_words']} words")

    if style["starts_lowercase_rate"] > 0.5:
        prompt_parts.append("- Tends to start messages with lowercase letters")
    else:
        prompt_parts.append("- Usually capitalizes the first letter of messages")

    if style["emoji_rate"] > 0.3:
        prompt_parts.append("- Uses emojis frequently")
    elif style["emoji_rate"] > 0.1:
        prompt_parts.append("- Uses emojis occasionally")
    else:
        prompt_parts.append("- Rarely uses emojis")

    if style["ends_with_period_rate"] < 0.1:
        prompt_parts.append("- Almost never ends messages with periods")
    elif style["ends_with_period_rate"] > 0.5:
        prompt_parts.append("- Frequently ends messages with periods")

    if style["ends_with_exclamation_rate"] > 0.2:
        prompt_parts.append("- Often uses exclamation marks")

    if style["all_caps_rate"] > 0.05:
        prompt_parts.append("- Sometimes writes in ALL CAPS for emphasis")

    if style["abbreviation_rate"] > 0.2:
        prompt_parts.append("- Frequently uses text abbreviations (lol, tbh, idk, etc.)")
    elif style["abbreviation_rate"] > 0.05:
        prompt_parts.append("- Occasionally uses text abbreviations")

    if style["short_message_rate"] > 0.4:
        prompt_parts.append("- Sends many short, quick messages rather than long ones")

    # Top vocabulary
    filler_words = {"the", "a", "an", "is", "are", "was", "were", "i", "you", "he",
                    "she", "it", "we", "they", "my", "your", "and", "or", "but", "in",
                    "on", "at", "to", "for", "of", "with", "that", "this", "not", "do",
                    "don't", "have", "has", "had", "be", "been", "am", "will", "would",
                    "can", "could", "should", "so", "if", "me", "just", "like", "what",
                    "how", "no", "yes", "ok", "oh", "its", "it's", "im", "i'm"}

    signature_words = [w for w, c in style["top_words"] if w not in filler_words and c >= 3][:15]
    if signature_words:
        prompt_parts.append(f"\n## Signature vocabulary: {', '.join(signature_words)}")

    signature_phrases = [p for p, c in style["top_bigrams"] if c >= 3][:10]
    if signature_phrases:
        prompt_parts.append(f"## Common phrases: {', '.join(signature_phrases)}")

    # Sample conversations
    prompt_parts.append(f"\n## Example conversations showing how {your_name} responds:")
    # Pick diverse samples spread across the conversation
    step = max(1, len(sample_pairs) // 15)
    samples = sample_pairs[::step][:15]

    for idx, pair in enumerate(samples, 1):
        prompt_parts.append(f"\n### Example {idx}")
        prompt_parts.append(f"{other_name}: {pair['incoming']}")
        prompt_parts.append(f"{your_name}: {pair['response']}")

    prompt_parts.append(f"""
## Critical Rules
1. Write EXACTLY like {your_name} — match their capitalization, punctuation, abbreviations, emoji usage, and message length.
2. Do NOT be more formal, polite, or verbose than the examples show.
3. Do NOT add greetings or sign-offs that {your_name} wouldn't use.
4. If {your_name} sends short fragmented messages, you should too.
5. If {your_name} uses slang or informal language, match that exactly.
6. Stay in character at all times. You ARE {your_name}.
7. Respond naturally to what {other_name} says based on the conversation patterns you've seen.
8. Keep the same energy, tone, and vibe as the real conversations.
""")

    return "\n".join(prompt_parts)
