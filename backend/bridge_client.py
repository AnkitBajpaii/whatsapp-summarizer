import httpx
from dotenv import load_dotenv
import os

# load_dotenv() reads the .env file and puts its values into environment variables.
# This is how we avoid hardcoding secrets or config in source code.
# It's equivalent to reading from appsettings.json in .NET.
load_dotenv()

BRIDGE_URL = os.getenv("BRIDGE_URL", "http://localhost:3000")

# A single shared httpx client with a timeout on all requests.
# If the bridge is down or unresponsive, we don't want to hang forever.
# 10 seconds is generous — the bridge should respond in milliseconds for
# status/qr/groups, and a few seconds at most for message fetches.
_client = httpx.Client(timeout=10.0)


def get_status() -> str:
    """
    Asks the bridge whether WhatsApp is connected.
    Returns one of three strings:
      "connected"    — authenticated and ready
      "awaiting_qr"  — waiting for the user to scan the QR code
      "initializing" — bridge just started, not yet determined
      "unreachable"  — bridge is not running at all
    """
    try:
        response = _client.get(f"{BRIDGE_URL}/status")
        response.raise_for_status()
        return response.json()["status"]
    except httpx.RequestError:
        # RequestError covers connection refused, timeouts, DNS failures, etc.
        # This happens when the Node.js bridge process is not running.
        return "unreachable"


def get_qr() -> str | None:
    """
    Fetches the current QR code string from the bridge.
    Returns the raw QR string if one is available, or None if the bridge
    is already authenticated (no QR to show).
    """
    try:
        response = _client.get(f"{BRIDGE_URL}/qr")
        if response.status_code == 404:
            # Bridge returns 404 when already authenticated — that is expected.
            return None
        response.raise_for_status()
        return response.json()["qr"]
    except httpx.RequestError:
        return None


def get_groups() -> list[dict]:
    """
    Fetches all WhatsApp groups the user belongs to.
    Returns a list of dicts: [{"id": "...", "name": "..."}, ...]
    Returns an empty list if the bridge is not ready or unreachable.
    """
    try:
        response = _client.get(f"{BRIDGE_URL}/groups")
        response.raise_for_status()
        return response.json()["groups"]
    except httpx.RequestError:
        return []
    except httpx.HTTPStatusError:
        # This fires when the bridge returns a 4xx/5xx — e.g. 503 when not ready.
        return []


def get_messages(group_id: str, since: int) -> dict:
    """
    Fetches messages from a specific group newer than the given unix timestamp.

    group_id — the WhatsApp group ID e.g. "120363407326770437@g.us"
    since    — unix timestamp (seconds). Only messages after this are returned.
               Pass 0 to get all available messages.

    Returns a dict:
    {
        "messages":      [...],   # list of {id, sender, body, timestamp}
        "oldest_fetched": int     # timestamp of the oldest message in the raw batch
                                  # used by the backend to detect gaps
    }
    Returns empty result if bridge is unreachable or not ready.
    """
    empty = {"messages": [], "oldest_fetched": None}

    try:
        response = _client.get(
            f"{BRIDGE_URL}/messages/{group_id}",
            params={"since": since}
        )
        response.raise_for_status()
        data = response.json()
        return {
            "messages": data.get("messages", []),
            "oldest_fetched": data.get("oldest_fetched")
        }
    except httpx.RequestError:
        return empty
    except httpx.HTTPStatusError:
        return empty
