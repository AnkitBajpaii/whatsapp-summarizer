const { Client, LocalAuth } = require('whatsapp-web.js');
const express = require('express');
const qrcode = require('qrcode-terminal');

const app = express();
const PORT = 3000;

// These two variables track the live state of the WhatsApp connection.
// They are updated by the client's event handlers below.
let qrCodeData = null; // holds the raw QR string when waiting for scan
let isReady = false;   // true once WhatsApp is authenticated and connected

// --- WhatsApp client setup ---

// LocalAuth tells the client to save the session to .wwebjs_auth/ on disk.
// This means after the first QR scan, every subsequent restart reconnects
// automatically without needing to scan again.
const client = new Client({
    authStrategy: new LocalAuth(),
    puppeteer: {
        headless: true,
        args: ['--no-sandbox', '--disable-setuid-sandbox']
    }
});

// Fired when the library generates a QR code for you to scan.
// This happens on first launch, or if the session expires.
client.on('qr', (qr) => {
    qrCodeData = qr;
    isReady = false;
    console.log('QR code ready. Scan with WhatsApp to authenticate.');
    // Print the QR directly in the terminal — useful during development
    // before we have the UI wired up.
    qrcode.generate(qr, { small: true });
});

// Fired when the QR has been scanned and credentials are confirmed.
client.on('authenticated', () => {
    console.log('WhatsApp authenticated successfully.');
    qrCodeData = null; // QR is no longer needed
});

// Fired when the client is fully connected and ready to receive commands.
client.on('ready', () => {
    isReady = true;
    console.log('WhatsApp client is ready.');
});

// Fired if authentication fails (e.g. QR expired before scanning).
client.on('auth_failure', (msg) => {
    console.error('Authentication failed:', msg);
    isReady = false;
});

// Fired when the client loses connection.
client.on('disconnected', (reason) => {
    console.log('WhatsApp disconnected:', reason);
    isReady = false;
});

// This kicks off the whole process — launches the headless browser,
// loads WhatsApp Web, and triggers the 'qr' or 'ready' event depending
// on whether a saved session exists.
client.initialize();

// --- HTTP endpoints ---

// GET /status
// The Python backend polls this to know whether the bridge is connected.
// Three possible states:
//   connected    — authenticated and ready to serve requests
//   awaiting_qr  — waiting for the user to scan the QR code
//   initializing — just started, not yet determined
app.get('/status', (req, res) => {
    if (isReady) {
        res.json({ status: 'connected' });
    } else if (qrCodeData) {
        res.json({ status: 'awaiting_qr' });
    } else {
        res.json({ status: 'initializing' });
    }
});

// GET /qr
// Returns the raw QR string. The frontend will turn this into a scannable image.
// Returns 404 if there is no QR to show (already authenticated).
app.get('/qr', (req, res) => {
    if (!qrCodeData) {
        return res.status(404).json({ error: 'No QR code available. Client may already be authenticated.' });
    }
    res.json({ qr: qrCodeData });
});

// GET /groups
// Returns all WhatsApp groups the user belongs to.
// Each group has an id (used in subsequent requests) and a display name.
app.get('/groups', async (req, res) => {
    if (!isReady) {
        return res.status(503).json({ error: 'WhatsApp client not ready' });
    }
    try {
        const chats = await client.getChats();
        const groups = chats
            .filter(chat => chat.isGroup)
            .map(chat => ({
                id: chat.id._serialized, // e.g. "1234567890-1234567890@g.us"
                name: chat.name
            }));
        res.json({ groups });
    } catch (err) {
        res.status(500).json({ error: err.message });
    }
});

// GET /messages/:groupId?since=<unix_timestamp>
// Returns messages from a specific group newer than the given unix timestamp.
// The 'since' parameter maps to last_seen in our database.
//
// Also returns oldest_fetched — the timestamp of the oldest message in the
// raw batch. The Python backend uses this to detect gaps: if oldest_fetched
// is newer than last_seen, some messages in between may have been missed.
app.get('/messages/:groupId', async (req, res) => {
    if (!isReady) {
        return res.status(503).json({ error: 'WhatsApp client not ready' });
    }

    const { groupId } = req.params;
    const since = parseInt(req.query.since) || 0;

    try {
        const chat = await client.getChatById(groupId);

        // Fetch the 100 most recent messages from this group.
        // whatsapp-web.js does not support fetching by timestamp directly —
        // it fetches the latest N messages. We then filter client-side.
        const messages = await chat.fetchMessages({ limit: 100 });

        // oldest_fetched tells us how far back this batch actually goes.
        // Used by the backend to detect if there is a gap between last_seen
        // and the start of what we fetched.
        const oldest_fetched = messages.length > 0
            ? Math.min(...messages.map(m => m.timestamp))
            : null;

        const filtered = messages
            .filter(msg => msg.timestamp > since && msg.body) // newer than last_seen, skip empty/media-only
            .map(msg => ({
                id: msg.id._serialized,
                sender: msg._data.notifyName || msg.author || 'Unknown',
                body: msg.body,
                timestamp: msg.timestamp
            }));

        res.json({
            groupId,
            since,
            oldest_fetched,
            messages: filtered
        });
    } catch (err) {
        res.status(500).json({ error: err.message });
    }
});

// Start the HTTP server. The Python backend will call these endpoints.
app.listen(PORT, () => {
    console.log(`Bridge running on http://localhost:${PORT}`);
});
