# WhatsApp-First CRM MVP

A lightweight FastAPI + SQLite MVP for tracking WhatsApp leads, updating lead statuses, and generating instant UPI payment links—with a built-in Meta WhatsApp Cloud API webhook and a local simulator dashboard.

## Features
- **Meta WhatsApp Webhook**: `GET /webhook` for verification and `POST /webhook` for incoming live messages.
- **Built-in Simulator**: Test incoming WhatsApp messages locally without needing Meta API keys right away.
- **Lead Tracker**: Stores leads in SQLite (`leads.db`) with statuses (`New`, `Quoted`, `Paid`) and quoted amounts in INR.
- **UPI Payment Link Generator**: Generates `upi://pay?...` deep links and automatically sends them via WhatsApp when Meta credentials are configured (otherwise previews them in the dashboard).

## Tech Stack
- **Backend**: FastAPI, Uvicorn, HTTPX, Pydantic
- **Database**: SQLite (auto-created as `leads.db` on startup)
- **Frontend**: Built-in single-page HTML/JS dashboard served at `/`

## Quick Setup

```bash
git clone [https://github.com/24f3003274-RISHABH/whatsapp-crm-mvp.git](https://github.com/24f3003274-RISHABH/whatsapp-crm-mvp.git)
cd whatsapp-crm-mvp

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run Locally

```bash
uvicorn main:app --host 0.0.0.0 --port 8005 --reload
```

Open `http://localhost:8005` in your browser. *(Change `--port` if `8005` is already in use.)*

## Environment Variables (Optional / Production)

To connect a real WhatsApp Business number and your client's UPI ID, create a `.env` file (or export these variables):

```env
WEBHOOK_VERIFY_TOKEN=rishabh_secret_123
WHATSAPP_TOKEN=your_meta_permanent_token
WHATSAPP_PHONE_NUMBER_ID=your_phone_number_id
BUSINESS_UPI_ID=yourname@upi
BUSINESS_NAME="Your Business Name"
```

### Connecting Meta WhatsApp Webhook
1. Expose your local server over HTTPS (e.g., via Cloudflare Tunnel).
2. In the **Meta Developer Portal → WhatsApp → Configuration**, set:
   - **Callback URL**: `https://<your-domain>/webhook`
   - **Verify Token**: Same value as `WEBHOOK_VERIFY_TOKEN`
3. Subscribe to the **`messages`** webhook field.

## API Endpoints
- `GET /` — Web dashboard
- `GET /webhook` — Meta webhook verification
- `POST /webhook` — Incoming WhatsApp messages (Meta payload)
- `GET /api/leads` — List all leads
- `POST /api/simulate` — Simulate an incoming WhatsApp message
- `POST /api/leads/{lead_id}` — Update lead status and amount
- `POST /api/leads/{lead_id}/send-upi` — Generate (and optionally send) a UPI payment link

## Future Upgrades
- Swap SQLite for PostgreSQL for multi-user/production use
- Add `setInterval(loadLeads, 5000)` to auto-refresh the dashboard
- Add a one-click `wa.me` fallback button and a "Follow Up" reminder button
