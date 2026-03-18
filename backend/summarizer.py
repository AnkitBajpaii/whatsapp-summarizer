from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# OpenAI() automatically reads the OPENAI_API_KEY environment variable.
# We do not need to pass the key explicitly — load_dotenv() already
# put it into the environment from our .env file.
_client = OpenAI()

# gpt-4o-mini is fast and inexpensive — well suited for summarization tasks.
# It handles long transcripts comfortably within its context window.
MODEL = "gpt-4o-mini"


def _build_transcript(messages: list[dict]) -> str:
    """
    Converts a list of message dicts into a readable transcript string.
    Each line is formatted as:  [Sender Name]: message body

    Messages are expected in chronological order (oldest first),
    which is how the bridge returns them.
    """
    lines = []
    for msg in messages:
        sender = msg.get("sender", "Unknown")
        body = msg.get("body", "")
        if body:
            lines.append(f"[{sender}]: {body}")
    return "\n".join(lines)


def summarize(group_name: str, messages: list[dict]) -> str:
    """
    Generates a one-paragraph narrative summary of a WhatsApp group's messages.

    group_name — display name of the group, included in the prompt for context
    messages   — list of {sender, body, timestamp} dicts, as returned by bridge_client

    Returns a plain string — the summary paragraph.
    Raises an exception if the OpenAI call fails (caller handles this).
    """
    transcript = _build_transcript(messages)

    prompt = f"""You are summarizing a WhatsApp group chat called "{group_name}".

Here are the messages in chronological order:

{transcript}

Write a single short paragraph in plain English describing what happened.
Do not use bullet points or headings. Do not start with phrases like "The group discussed" or "Members talked about".
Just describe what happened naturally, as if telling a friend what you missed."""

    response = _client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "user", "content": prompt}
        ],
        temperature=0.4,  # lower temperature = more factual, less creative
        max_tokens=300    # a short paragraph does not need more than this
    )

    return response.choices[0].message.content.strip()
