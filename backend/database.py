import sqlite3
import time
from pathlib import Path

# The database file lives in the backend folder.
# Path(__file__) gives us the location of this file (database.py),
# .parent gives us the folder it's in, so the .db file stays next to our code.
DB_PATH = Path(__file__).parent / "summarizer.db"


def get_connection():
    """
    Opens and returns a connection to the SQLite database.
    check_same_thread=False is needed because FastAPI handles requests
    on multiple threads — without this SQLite would raise an error.
    """
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    # Row factory makes rows behave like dictionaries (row["name"])
    # instead of plain tuples (row[0]). Much easier to work with.
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """
    Creates the database tables if they do not already exist.
    Safe to call every time the app starts — it will not overwrite existing data.
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS groups (
            id          TEXT    PRIMARY KEY,
            name        TEXT    NOT NULL,
            last_seen   INTEGER NOT NULL DEFAULT 0
        )
    """)

    # Each row here is one summary run for one group.
    # A group can have many summaries over time but we only ever display the latest.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS summaries (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id     TEXT    NOT NULL,
            summary      TEXT    NOT NULL,
            fetched_from INTEGER NOT NULL,
            fetched_to   INTEGER NOT NULL,
            created_at   INTEGER NOT NULL,
            FOREIGN KEY (group_id) REFERENCES groups(id)
        )
    """)

    conn.commit()
    conn.close()


def upsert_groups(groups: list[dict]):
    """
    Syncs the group list from the bridge into our database.
    'Upsert' means insert if the group is new, update the name if it already exists.
    Crucially, this never touches last_seen — we do not want to reset read state
    just because we refreshed the group list.

    groups: list of dicts with 'id' and 'name' keys, as returned by the bridge.
    """
    conn = get_connection()
    cursor = conn.cursor()

    for group in groups:
        cursor.execute("""
            INSERT INTO groups (id, name, last_seen)
            VALUES (:id, :name, 0)
            ON CONFLICT(id) DO UPDATE SET name = excluded.name
        """, {"id": group["id"], "name": group["name"]})

    conn.commit()
    conn.close()


def get_groups() -> list[dict]:
    """
    Returns all groups from the database, ordered alphabetically by name.
    Each row includes id, name, and last_seen.
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT id, name, last_seen FROM groups ORDER BY name")
    rows = cursor.fetchall()
    conn.close()

    # Convert Row objects to plain dicts so they are easy to work with
    # and can be serialized to JSON by FastAPI.
    return [dict(row) for row in rows]


def get_last_seen(group_id: str) -> int:
    """
    Returns the last_seen unix timestamp for a single group.
    Returns 0 if the group is not found (treat as never seen).
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT last_seen FROM groups WHERE id = ?", (group_id,))
    row = cursor.fetchone()
    conn.close()

    return row["last_seen"] if row else 0


def mark_as_read(group_id: str):
    """
    Advances last_seen to the current time for a group.
    Called when the user clicks "Mark as read" in the UI.
    This is the only place last_seen ever changes — intentionally explicit.
    """
    now = int(time.time())
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "UPDATE groups SET last_seen = ? WHERE id = ?",
        (now, group_id)
    )

    conn.commit()
    conn.close()


def save_summary(group_id: str, summary: str, fetched_from: int, fetched_to: int):
    """
    Stores a summary after OpenAI generates it.
    fetched_from — timestamp of the oldest message in the batch (used for gap detection)
    fetched_to   — timestamp of the newest message in the batch (shown in the UI)
    """
    now = int(time.time())
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO summaries (group_id, summary, fetched_from, fetched_to, created_at)
        VALUES (?, ?, ?, ?, ?)
    """, (group_id, summary, fetched_from, fetched_to, now))

    conn.commit()
    conn.close()


def get_latest_summary(group_id: str) -> dict | None:
    """
    Returns the most recently generated summary for a group.
    Returns None if no summary exists yet (group has never been summarized).
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT summary, fetched_from, fetched_to, created_at
        FROM summaries
        WHERE group_id = ?
        ORDER BY created_at DESC
        LIMIT 1
    """, (group_id,))

    row = cursor.fetchone()
    conn.close()

    return dict(row) if row else None
