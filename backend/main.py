from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pathlib import Path
import database
import bridge_client
import summarizer

app = FastAPI()


# on_event("startup") runs once when the server starts — before it accepts
# any requests. This is where we initialise the database tables.
# Think of it like Application_Start in .NET or a hosted service's StartAsync.
@app.on_event("startup")
def on_startup():
    database.init_db()


# --- API endpoints ---

@app.get("/api/status")
def get_status():
    """
    Returns the current bridge connection state.
    The onboarding screen polls this to know when to stop showing the QR code.
    """
    status = bridge_client.get_status()
    return {"status": status}


@app.get("/api/qr")
def get_qr():
    """
    Returns the QR code string for the onboarding screen.
    The frontend converts this string into a scannable QR image.
    Returns 404 if the bridge is already authenticated — no QR to show.
    """
    qr = bridge_client.get_qr()
    if qr is None:
        raise HTTPException(status_code=404, detail="No QR available. Bridge may already be authenticated.")
    return {"qr": qr}


@app.get("/api/groups")
def get_groups():
    """
    Returns all known groups with their last_seen timestamp and latest summary.
    This is what the main screen renders on load.
    """
    return _groups_with_summaries()


@app.post("/api/summarize")
def summarize_all():
    """
    The core action — triggered when the user clicks Summarize All.

    For each group:
      - Fetches messages from the bridge since last_seen
      - Skips groups with no new messages (OpenAI is not called)
      - Summarizes groups that have new messages
      - Saves the summary to the database

    Returns the full updated group list so the UI can re-render in place.
    """
    # Sync the group list from the bridge into the database.
    # This keeps group names up to date and picks up any new groups.
    bridge_groups = bridge_client.get_groups()
    if not bridge_groups:
        raise HTTPException(
            status_code=503,
            detail="Bridge is not connected or returned no groups."
        )
    database.upsert_groups(bridge_groups)

    # Now process each group
    db_groups = database.get_groups()
    for group in db_groups:
        last_seen = group["last_seen"]

        result = bridge_client.get_messages(group["id"], since=last_seen)
        messages = result["messages"]
        oldest_fetched = result["oldest_fetched"]

        # No new messages since last_seen — skip silently, do not call OpenAI
        if not messages:
            continue

        try:
            summary_text = summarizer.summarize(group["name"], messages)
        except Exception as e:
            # If OpenAI fails for one group, log the error and move on.
            # We don't want a single failure to abort the whole summarization run.
            print(f"[summarize] Failed for '{group['name']}': {e}")
            continue

        # fetched_from is the oldest timestamp in the raw bridge batch (before
        # filtering). This is what we use later to detect gaps between
        # last_seen and what we could actually retrieve.
        fetched_from = oldest_fetched or messages[0]["timestamp"]
        fetched_to = messages[-1]["timestamp"]

        database.save_summary(group["id"], summary_text, fetched_from, fetched_to)

    return _groups_with_summaries()


@app.post("/api/groups/{group_id}/mark-read")
def mark_as_read(group_id: str):
    """
    Advances last_seen to now for a specific group.
    Called when the user clicks "Mark as read" on a group card.
    """
    database.mark_as_read(group_id)
    return {"ok": True}


# --- Shared helper ---

def _groups_with_summaries() -> dict:
    """
    Fetches all groups from the database and attaches the latest summary
    to each one. Used by both GET /api/groups and POST /api/summarize.

    A summary is only returned if it was generated AFTER the group was last
    marked as read. A summary older than last_seen is stale — the user has
    already acknowledged those messages, so the card should show as dimmed.
    """
    groups = database.get_groups()
    result = []
    for group in groups:
        summary = database.get_latest_summary(group["id"])
        if summary and summary["created_at"] <= group["last_seen"]:
            summary = None
        result.append({**group, "summary": summary})
    return {"groups": result}


# --- Frontend static file serving ---

# Serve the frontend folder at "/".
# FastAPI checks API routes first, so /api/* endpoints always win.
# Everything else (/, /index.html, any .css/.js files) is served from here.
# This means the whole app runs from a single process on a single port.
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
