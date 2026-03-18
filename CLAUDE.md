# CLAUDE.md — WhatsApp Group Summarizer

This file gives Claude context about the project we are building and how we want to work together. Read this at the start of every session before writing any code.

---

## About Me

I am a backend .NET engineer learning Python. I am new to this stack so I need you to:
- Explain what you are building before you write it
- Explain why you made certain decisions, not just what the code does
- Never assume I know a library or concept — briefly explain new things as they come up
- Treat errors as learning moments — explain what the error means before fixing it

---

## How We Work Together

- **One task at a time.** We have a phased plan. Finish one task completely, make sure I understand it, then move to the next. Never jump ahead.
- **Design before code.** We always agree on what we are building and why before writing any code. If something feels unclear, we talk it through first.
- **Explain before moving on.** After writing code, explain what it does and why it is structured that way. I should understand every file we create.
- **Errors are learning moments.** When something breaks, first explain what the error means and why it happened, then fix it.
- **Never write the entire codebase at once.** Build incrementally. Small, working, understandable pieces.
- **Ask before assuming.** If a requirement is unclear, ask me rather than making assumptions and writing code I did not expect.

---

## Product We Are Building

### Problem
The developer is part of multiple WhatsApp groups and does not have time to open each one and catch up on conversations. The goal is a tool that — whenever asked — goes through all WhatsApp groups, picks up messages from where the user last left off, and gives a concise summary per group.

### Stack
- **WhatsApp bridge** — whatsapp-web.js (Node.js), QR code auth, exposes messages over local HTTP
- **Backend** — Python, FastAPI, SQLite
- **Summarization** — OpenAI GPT (narrative paragraph per group)
- **Frontend** — Simple web UI served by FastAPI

### Authentication
WhatsApp does not use phone number and password. It uses QR code pairing — the same mechanism as WhatsApp Web. The user scans a QR code once, the session is persisted locally, and the app reconnects automatically on subsequent runs.

### Core Mechanic — last_seen
- Each group tracks a `last_seen` unix timestamp in SQLite
- Only messages newer than `last_seen` are fetched and summarized
- `last_seen` only advances when the user explicitly clicks "Mark as read" — NOT automatically after summarizing
- This means if the user reads a summary but does not mark it, they will see the same messages again next time — this is intentional

### App Flow
1. First launch → onboarding screen with QR code to pair WhatsApp account
2. Once paired → main groups screen
3. User hits Summarize All → app fetches new messages for every group since their individual `last_seen`
4. Groups with no new messages are skipped silently — OpenAI is not called for them
5. Groups with new messages get a one paragraph narrative summary
6. User reads summaries, clicks "Mark as read" per group, done

### last_seen Behavior
- App owns read state — does not sync with WhatsApp's internal read state
- Explicit "Mark as read" advances `last_seen` to now
- Unmarked groups carry forward their old `last_seen` into the next run
- Groups with no new messages are skipped silently

### Fetch Transparency
- Each summary shows how far back the fetched messages go
- If there is a gap between `last_seen` and the oldest fetched message, show a subtle warning: "note: messages before Xhr ago may be missing"

### Summary Format
- One short narrative paragraph per group
- Plain language, no bullet points, no sections — just what happened

---

## UI

### Onboarding Screen (first time only)
- Displays QR code with instructions to scan
- Once scanned, moves to main screen and never shows again unless session expires

### Main Screen
- List of all WhatsApp groups
- Each group card shows group name and how long ago it was last marked as read
- Single Summarize All button at the top
- After summarization, page updates in place — summaries appear inline below each group name
- No page navigation, no modals

### Group Card States
- **Has new messages** — highlighted, summary paragraph shown after Summarize All, "Mark as read" button visible
- **No new messages** — dimmed, no summary, stays out of your way
- **Fetch gap warning** — subtle note below summary if older messages may have been missed

### Intentionally Excluded (for now)
- No per-group summarize buttons
- No search or filters
- No settings page
- No message history view

---

## Build Phases

### Phase 1 — Foundation
1. Project structure and setup — folder layout, dependencies, config
2. WhatsApp bridge — Node.js bridge with whatsapp-web.js, QR auth, expose messages over HTTP

### Phase 2 — Backend
3. Database layer — SQLite schema, last_seen tracking, message storage
4. Bridge client — Python service that talks to the Node.js bridge
5. Summarization service — OpenAI integration, prompt design for narrative summaries
6. API layer — FastAPI endpoints that wire everything together

### Phase 3 — Frontend
7. Onboarding screen — QR code display, session state detection
8. Main groups screen — group list, card states, Summarize All button, Mark as read

### Phase 4 — Polish
9. Fetch gap detection — transparency warning logic
10. End to end testing — run through the full flow, fix rough edges

### Phase 5 — Deployment
11. Deployment strategy — hosting options, reverse proxy, process management, keeping the WhatsApp session alive on a remote server, security considerations

---

## Instructions for Claude

At the end of every completed task, update the **Current Status** section below. Include:
- What was just completed
- Any decisions made during that task worth remembering
- What the next task is

Do this automatically without being asked. Never leave Current Status stale.

---

## Current Status

**Phase 1, Task 1 — Complete**

Project structure and all config files created:
- `bridge/package.json` — declares whatsapp-web.js, express, qrcode-terminal
- `backend/requirements.txt` — FastAPI, uvicorn, httpx, openai, python-dotenv
- `backend/.env.example` — template for OPENAI_API_KEY and BRIDGE_URL
- `.gitignore` files in place — session credentials and secrets excluded from git
- `README.md` — startup instructions for both services

Decisions made:
- Bridge runs on port 3000, backend on port 8000
- Frontend is served by FastAPI as static files — no separate frontend server needed

---

**Phase 1, Task 2 — Complete**

WhatsApp bridge built and verified working (`bridge/index.js`):
- QR code auth working — session persisted to `.wwebjs_auth/`
- `/status` endpoint returns connected/awaiting_qr/initializing
- `/qr` endpoint returns raw QR string for the UI
- `/groups` endpoint returns all groups (41 groups confirmed working)
- `/messages/:groupId?since=<timestamp>` returns filtered messages with oldest_fetched for gap detection
- Fetches last 100 messages per group and filters client-side by timestamp

Decisions made:
- Message fetch limit set to 100 — sufficient for most groups, can be raised later
- `oldest_fetched` returned on every message response — Python backend uses this for gap detection

---

**Phase 2, Task 3 — Complete**

Database layer built and verified (`backend/database.py`):
- `init_db()` — creates groups and summaries tables on first run
- `upsert_groups()` — syncs group list from bridge, never resets last_seen
- `get_groups()` — returns all groups ordered by name
- `get_last_seen()` — returns last_seen timestamp for a group
- `mark_as_read()` — advances last_seen to now (only explicit user action changes this)
- `save_summary()` — stores OpenAI summary with fetched_from/fetched_to for gap detection
- `get_latest_summary()` — retrieves most recent summary for a group

Decisions made:
- Raw messages are not stored — fetched fresh from bridge on every summarization run
- `fetched_from` stored with each summary to enable gap detection later (Task 9)
- Each function opens and closes its own connection — simple and safe for FastAPI's threaded model

**Phase 2, Task 4 — Complete**

Bridge client built and verified (`backend/bridge_client.py`):
- `get_status()` — returns connected/awaiting_qr/initializing/unreachable
- `get_qr()` — returns QR string or None if already authenticated
- `get_groups()` — returns list of {id, name}, tested with 41 real groups
- `get_messages(group_id, since)` — returns {messages, oldest_fetched}, tested with live data

Decisions made:
- Shared `httpx.Client` with 10 second timeout — avoids hanging if bridge is down
- All functions return safe empty values on error — caller never needs to handle exceptions
- `openai` version bumped to `>=1.109.1` in requirements.txt to resolve conflict with langchain-openai in the environment

**Phase 2, Task 5 — Complete**

Summarization service built and verified (`backend/summarizer.py`):
- `summarize(group_name, messages)` — calls OpenAI gpt-4o-mini, returns a narrative paragraph
- `_build_transcript()` — formats messages as "[Sender]: body" lines before sending to OpenAI
- Tested live against real WhatsApp group — clean output confirmed

Decisions made:
- Model: gpt-4o-mini — fast and cheap, sufficient for summarization
- temperature=0.4 — factual output, low creativity
- max_tokens=300 — enough for a short paragraph with headroom
- Prompt instructs model to avoid "The group discussed..." style openers

**Phase 2, Task 6 — Complete**

API layer built and verified (`backend/main.py`):
- `GET /api/status` — bridge connection state
- `GET /api/qr` — QR code string for onboarding
- `GET /api/groups` — all groups with last_seen and latest summary
- `POST /api/summarize` — syncs groups, summarizes all with new messages, returns updated list
- `POST /api/groups/{group_id}/mark-read` — advances last_seen to now
- Frontend static files mounted at "/" — served by FastAPI, no separate server needed
- Full flow tested live: 41 groups synced, 31 summarized, 10 correctly skipped (no new messages)

Decisions made:
- Groups are only synced to DB when /api/summarize is called — empty on first load, populated after first summarize run
- Per-group OpenAI failures are logged and skipped — one failure does not abort the whole run
- `_groups_with_summaries()` is a shared helper used by both GET /api/groups and POST /api/summarize

**Phase 3, Task 7 — Complete**

Onboarding screen built (`frontend/index.html`):
- Polls /api/status every 3 seconds via setInterval
- If already connected on load → skips QR, goes straight to main screen
- If awaiting_qr → fetches QR string from /api/qr, renders with qrcodejs (CDN)
- QR refreshes automatically if WhatsApp regenerates it
- showMain() toggles CSS display — no page navigation

Decisions made:
- Single index.html with two divs (#onboarding, #main) toggled by JS — no routing needed
- qrcodejs via CDN — no build system required
- Task 8 will hook into showMain() to trigger group loading on transition

**Phase 3, Task 8 — Complete**

Main groups screen built (frontend/index.html updated):
- Summarize All button with disabled + loading state during POST /api/summarize
- Group cards in two states: has-summary (green left border) and no-summary (dimmed)
- Cards sorted: summarized groups first, dimmed groups at the bottom
- Last read timestamp shown on every card using relative time (timeAgo)
- Mark as read button calls POST /api/groups/{id}/mark-read, reloads group list
- Gap warning shown if fetched_from > last_seen (messages may have been missed)
- escapeHtml() used for all user-provided strings to prevent XSS
- showMain() wired to loadGroups() — onboarding transitions directly into group list

**Phase 4, Task 9 — Complete**

Fetch gap detection verified end to end:
- Condition: fetched_from > last_seen AND last_seen > 0
- fetched_from = oldest timestamp in raw 100-msg bridge batch (how far back we can see)
- last_seen = when user last marked as read (the target we need to reach)
- Gap means: the group had more messages than the 100-msg fetch limit can cover
- Tested: last_seen=100 days ago, fetched_from=79 days ago → gap of ~21 days correctly detected
- No gap for first-time users (last_seen=0) — intentional, nothing to compare against
- To increase coverage: raise limit in bridge/index.js (currently 100)
- UI already shows: "note: messages before Xhr ago may be missing"

**Phase 4, Task 10 — Complete**

End to end testing completed. One bug found and fixed:

Bug: _groups_with_summaries() returned stale summaries after mark-as-read.
  After clicking "Mark as read", last_seen advanced past summary.created_at,
  but the old summary was still returned — card stayed highlighted instead of dimming.
Fix: Added check in _groups_with_summaries() — suppress any summary where
  summary.created_at <= last_seen. Verified before/after with real data.

Full flow verified via API:
- GET /api/status → connected
- GET /api/groups → 41 groups, 31 with summaries, correct structure
- POST /api/summarize → syncs groups, summarizes, returns updated list
- POST /api/groups/{id}/mark-read → advances last_seen, stale summary suppressed
- Gap detection → correctly triggers when fetched_from > last_seen > 0

**All 10 tasks complete. Phase 5 (Deployment) is next when ready.**
