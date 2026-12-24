import os
import sqlite3
from datetime import datetime
from urllib.parse import urlencode
from fastapi import FastAPI, Request, Query, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel
import httpx

app = FastAPI(title="WhatsApp-First CRM MVP")

DB_PATH = "leads.db"
VERIFY_TOKEN = os.getenv("WEBHOOK_VERIFY_TOKEN", "rishabh_secret_123")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "")
PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
BUSINESS_UPI_ID = os.getenv("BUSINESS_UPI_ID", "demo@upi")
BUSINESS_NAME = os.getenv("BUSINESS_NAME", "My Local Business")


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phone TEXT UNIQUE,
            name TEXT,
            last_message TEXT,
            status TEXT DEFAULT 'New',
            amount REAL DEFAULT 0,
            updated_at TEXT
        )
    """)
    conn.commit()
    conn.close()


init_db()


def upsert_lead(phone: str, name: str, message: str):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        INSERT INTO leads (phone, name, last_message, status, updated_at)
        VALUES (?, ?, ?, 'New', ?)
        ON CONFLICT(phone) DO UPDATE SET
            name = excluded.name,
            last_message = excluded.last_message,
            updated_at = excluded.updated_at
    """, (phone, name, message, now))
    conn.commit()
    conn.close()


def make_upi_link(amount: float, note: str) -> str:
    params = {
        "pa": BUSINESS_UPI_ID,
        "pn": BUSINESS_NAME,
        "am": f"{amount:.2f}",
        "cu": "INR",
        "tn": note,
    }
    return f"upi://pay?{urlencode(params)}"


# --- Meta WhatsApp Webhook Verification ---
@app.get("/webhook")
def verify_webhook(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_verify_token: str = Query(None, alias="hub.verify_token"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
):
    if hub_mode == "subscribe" and hub_verify_token == VERIFY_TOKEN:
        return PlainTextResponse(hub_challenge)
    raise HTTPException(status_code=403, detail="Verification failed")


# --- Incoming WhatsApp Messages (Live Meta Payload) ---
@app.post("/webhook")
async def receive_webhook(request: Request):
    data = await request.json()
    try:
        entry = data["entry"][0]["changes"][0]["value"]
        if "messages" in entry:
            msg = entry["messages"][0]
            phone = msg["from"]
            text = msg.get("text", {}).get("body", "[non-text message]")
            name = entry.get("contacts", [{}])[0].get("profile", {}).get("name", phone)
            upsert_lead(phone, name, text)
    except (KeyError, IndexError):
        pass
    return {"status": "ok"}


# --- Dashboard APIs ---
@app.get("/api/leads")
def list_leads():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM leads ORDER BY updated_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


class SimulateMsg(BaseModel):
    phone: str
    name: str
    message: str


@app.post("/api/simulate")
def simulate_message(payload: SimulateMsg):
    upsert_lead(payload.phone, payload.name, payload.message)
    return {"ok": True}


class UpdateLead(BaseModel):
    status: str
    amount: float


@app.post("/api/leads/{lead_id}")
def update_lead(lead_id: int, payload: UpdateLead):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "UPDATE leads SET status = ?, amount = ?, updated_at = ? WHERE id = ?",
        (payload.status, payload.amount, now, lead_id),
    )
    conn.commit()
    conn.close()
    return {"ok": True}


@app.post("/api/leads/{lead_id}/send-upi")
async def send_upi(lead_id: int, payload: UpdateLead):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    lead = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
    conn.close()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    upi_link = make_upi_link(payload.amount, f"Payment for {lead['name']}")
    msg_text = f"Hi {lead['name']}, please complete your payment of Rs. {payload.amount:.2f} via UPI: {upi_link}"

    sent_live = False
    if WHATSAPP_TOKEN and PHONE_NUMBER_ID:
        url = f"https://graph.facebook.com/v21.0/{PHONE_NUMBER_ID}/messages"
        headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}"}
        body = {
            "messaging_product": "whatsapp",
            "to": lead["phone"],
            "type": "text",
            "text": {"body": msg_text},
        }
        async with httpx.AsyncClient() as client:
            res = await client.post(url, headers=headers, json=body)
            sent_live = res.status_code == 200

    # Mark as Quoted automatically
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "UPDATE leads SET status = 'Quoted', amount = ?, updated_at = ? WHERE id = ?",
        (payload.amount, now, lead_id),
    )
    conn.commit()
    conn.close()

    return {"upi_link": upi_link, "message": msg_text, "sent_live": sent_live}


# --- Minimal Web Dashboard ---
@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <title>WhatsApp-First CRM MVP</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 960px; margin: 2rem auto; padding: 0 1rem; background: #f8fafc; color: #0f172a; }
    h1 { margin-bottom: 0.25rem; }
    .card { background: #fff; padding: 1rem 1.25rem; border-radius: 10px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); margin-bottom: 1.25rem; }
    input, select, button { padding: 0.45rem 0.65rem; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 0.9rem; }
    button { background: #16a34a; color: #fff; border: none; cursor: pointer; font-weight: 600; }
    button:hover { background: #15803d; }
    table { width: 100%; border-collapse: collapse; margin-top: 0.5rem; }
    th, td { text-align: left; padding: 0.6rem; border-bottom: 1px solid #e2e8f0; font-size: 0.9rem; }
    .badge { padding: 0.2rem 0.5rem; border-radius: 99px; font-size: 0.78rem; background: #e2e8f0; }
    #output { margin-top: 0.75rem; font-size: 0.85rem; color: #166534; word-break: break-all; }
  </style>
</head>
<body>
  <h1>WhatsApp-First CRM (MVP)</h1>
  <p style="color:#64748b;margin-top:0">Simulate incoming WhatsApp leads, track status, and send UPI payment links.</p>

  <div class="card">
    <strong>Simulate Incoming WhatsApp Message</strong>
    <div style="display:flex;gap:0.5rem;margin-top:0.6rem;flex-wrap:wrap">
      <input id="simPhone" placeholder="Phone (e.g. 919876543210)" value="919876543210" />
      <input id="simName" placeholder="Name" value="Rahul Sharma" />
      <input id="simMsg" placeholder="Message" value="Hi, what is the price for a haircut?" style="flex:1;min-width:200px" />
      <button onclick="simulate()">Receive Message</button>
    </div>
  </div>

  <div class="card">
    <strong>Leads</strong>
    <table>
      <thead>
        <tr><th>Name</th><th>Phone</th><th>Last Message</th><th>Status</th><th>Amount (₹)</th><th>Actions</th></tr>
      </thead>
      <tbody id="tbody"></tbody>
    </table>
    <div id="output"></div>
  </div>

<script>
async function loadLeads() {
  const res = await fetch('/api/leads');
  const leads = await res.json();
  const tbody = document.getElementById('tbody');
  tbody.innerHTML = leads.map(l => `
    <tr>
      <td><strong>${l.name}</strong></td>
      <td>${l.phone}</td>
      <td>${l.last_message}</td>
      <td>
        <select id="st-${l.id}" onchange="saveLead(${l.id})">
          <option ${l.status==='New'?'selected':''}>New</option>
          <option ${l.status==='Quoted'?'selected':''}>Quoted</option>
          <option ${l.status==='Paid'?'selected':''}>Paid</option>
        </select>
      </td>
      <td><input id="am-${l.id}" type="number" value="${l.amount || 500}" style="width:85px" /></td>
      <td>
        <button onclick="sendUpi(${l.id})">Generate UPI Link</button>
      </td>
    </tr>
  `).join('');
}

async function simulate() {
  await fetch('/api/simulate', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      phone: document.getElementById('simPhone').value,
      name: document.getElementById('simName').value,
      message: document.getElementById('simMsg').value
    })
  });
  loadLeads();
}

async function saveLead(id) {
  await fetch(`/api/leads/${id}`, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      status: document.getElementById(`st-${id}`).value,
      amount: parseFloat(document.getElementById(`am-${id}`).value || 0)
    })
  });
  loadLeads();
}

async function sendUpi(id) {
  const res = await fetch(`/api/leads/${id}/send-upi`, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      status: 'Quoted',
      amount: parseFloat(document.getElementById(`am-${id}`).value || 0)
    })
  });
  const data = await res.json();
  document.getElementById('output').innerHTML =
    `<strong>${data.sent_live ? 'Sent via WhatsApp!' : 'Preview (No Meta token set):'}</strong> ${data.message}`;
  loadLeads();
}

loadLeads();
</script>
</body>
</html>
"""
