# WhatsApp Group Summarizer

Summarizes all your WhatsApp groups on demand. One button — every group, exactly what you missed since you last checked.

- **Self-hosted** — your messages never leave your machine
- **last_seen tracking** — summarizes exactly what's new, not an arbitrary last N messages
- **Skips silent groups** — OpenAI is only called for groups with new messages

---

## Prerequisites

| Tool | Version | Check |
|------|---------|-------|
| Node.js | 18+ | `node --version` |
| Python | 3.10+ | `python --version` |
| An OpenAI API key | — | [platform.openai.com](https://platform.openai.com) |

---

## First-time setup

### 1. Clone and enter the project

```bash
cd whatsapp-summarizer
```

### 2. Install bridge dependencies

```bash
cd bridge
npm install
cd ..
```

### 3. Install backend dependencies

```bash
cd backend
pip install -r requirements.txt
cd ..
```

### 4. Add your OpenAI key

```bash
cp backend/.env.example backend/.env
```

Open `backend/.env` and replace `your-openai-api-key-here` with your real key:

```
OPENAI_API_KEY=sk-...
BRIDGE_URL=http://localhost:3000
```

---

## Running the app

You need **two terminals** — one for the bridge, one for the backend.

**Terminal 1 — WhatsApp bridge:**
```bash
cd bridge
node index.js
```

**Terminal 2 — Backend:**
```bash
cd backend
uvicorn main:app --port 8000
```

Then open **http://localhost:8000** in your browser.

---

## First launch — pairing WhatsApp

On first run, you'll see a QR code on screen.

1. Open WhatsApp on your phone
2. Go to **Settings → Linked Devices → Link a Device**
3. Scan the QR code

Once scanned, the app moves to the main screen automatically. Your session is saved — you won't need to scan again unless you unlink the device from your phone.

---

## Using the app

1. Click **Summarize All**
2. Wait ~30 seconds while the app fetches messages and summarizes each group
3. Read the summaries
4. Click **Mark as read** on groups you've caught up on

Groups you mark as read will be skipped in the next run — only new messages since that point will be summarized.

---

## How it works

```
WhatsApp (your phone)
      ↕  QR pairing
  bridge/          ← Node.js process, mimics WhatsApp Web, runs on port 3000
      ↕  HTTP
  backend/         ← Python/FastAPI, stores state in SQLite, calls OpenAI, runs on port 8000
      ↕  serves
  frontend/        ← Plain HTML/JS, opened in your browser
```

**last_seen** — each group tracks when you last marked it as read. Only messages newer than that timestamp are fetched and summarized. Marking as read is always explicit — never automatic.

**Gap warning** — the bridge fetches the last 100 messages per group. If a group is very active and 100 messages don't reach back to your last_seen point, a subtle note will appear under the summary: *"note: messages before Xhr ago may be missing"*.

---

## Project structure

```
whatsapp-summarizer/
├── bridge/
│   ├── index.js          # WhatsApp bridge — QR auth, HTTP endpoints
│   └── package.json
├── backend/
│   ├── main.py           # FastAPI app — API endpoints
│   ├── database.py       # SQLite — groups, last_seen, summaries
│   ├── bridge_client.py  # HTTP client for the bridge
│   ├── summarizer.py     # OpenAI summarization
│   ├── requirements.txt
│   └── .env.example      # Copy to .env and add your key
└── frontend/
    └── index.html        # Single-page UI
```

---

## Troubleshooting

**QR code not showing**
Make sure `node index.js` is running in the `bridge/` folder before starting the backend.

**"Bridge not connected" error**
The backend can't reach the bridge. Check that Terminal 1 (bridge) is still running and shows `WhatsApp client is ready.`

**Summarize takes a long time**
Normal — each group with new messages makes one OpenAI call. 10 active groups ≈ 20 seconds.

**Session expired / need to re-scan QR**
Open WhatsApp on your phone → Linked Devices → unlink the old session → restart the bridge. A fresh QR will appear.
