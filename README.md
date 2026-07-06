# Dhamitee Christian School — Matero Branch Chatbot

An informational chatbot for Dhamitee Christian School (Matero Branch, Lusaka, Zambia). It answers parent questions about fees, uniforms, stationery, canteen, payment methods, and contact details — powered by OpenAI and served via FastAPI.

Optionally works as a **WhatsApp bot** via Meta WhatsApp Business Cloud.

> **Demo scope:** conversation only — no database, no CRM, no calendar.

---

## Features

- Web chat UI (no login required)
- Answers grounded strictly in `school_knowledge.md` — no hallucinated fees or bank details
- Grade-aware responses (Pre-School / Lower Primary / Upper Primary)
- WhatsApp integration via Meta Cloud API webhooks (optional)
- Docker-ready, deployable to Fly.io (or any container host)

---

## Project layout

```
school-chatbot-demo/
├── app/
│   ├── main.py            # FastAPI routes
│   ├── chat_agent.py      # OpenAI chat logic
│   ├── config.py          # Loads knowledge + builds system prompt
│   └── __init__.py
├── static/
│   ├── index.html         # Chat UI
│   ├── style.css
│   └── app.js
├── school_knowledge.md    # ← Edit this to update fees / contacts
├── whatsapp_api.py        # Meta WhatsApp Cloud API client
├── Dockerfile
├── fly.toml               # Fly.io config
├── requirements.txt
├── .env.example
└── README.md
```

---

## Quick start (local)

**Requirements:** Python 3.10+

```bash
# 1. Clone & enter the project
git clone https://github.com/<your-username>/<your-repo>.git
cd school-chatbot-demo

# 2. Create virtual environment
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
copy .env.example .env        # Windows
# cp .env.example .env        # macOS / Linux
# Then open .env and set OPENAI_API_KEY

# 5. Run
python -m uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

Open **http://127.0.0.1:8080** in your browser.

---

## Environment variables

Copy `.env.example` to `.env` and fill in the values.

| Variable | Required | Description |
|---|---|---|
| `OPENAI_API_KEY` | ✅ Yes | Your OpenAI API key |
| `OPENAI_MODEL` | No | Model to use (default: `gpt-4o-mini`) |
| `WHATSAPP_TOKEN` | WhatsApp only | Meta permanent access token |
| `WHATSAPP_PHONE_ID` | WhatsApp only | Meta phone number ID |
| `WEBHOOK_VERIFY_TOKEN` | WhatsApp only | Token for Meta webhook verification |

> `.env` is in `.gitignore` — it will never be committed.

---

## Updating school information

Edit **`school_knowledge.md`** — this is the single source of truth for all fees, contacts, and policies. The system prompt is built from this file at startup.

**Restart the server after any changes.**

---

## API reference

| Method | Path | Body | Description |
|---|---|---|---|
| `GET` | `/` | — | Chat UI |
| `POST` | `/api/chat` | `{"text": "..."}` | Get assistant reply |
| `POST` | `/api/reset` | — | Clear conversation history |
| `GET` | `/webhook` | query params | Meta webhook verification |
| `POST` | `/webhook` | JSON payload | Receive & reply to WhatsApp messages |

---

## WhatsApp setup

1. Set `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_ID`, and `WEBHOOK_VERIFY_TOKEN` in your environment.
2. Deploy the app to a public HTTPS URL (see below).
3. In [Meta for Developers](https://developers.facebook.com/), go to your WhatsApp app → Webhooks → set the URL to `https://<your-host>/webhook` and the verify token to match `WEBHOOK_VERIFY_TOKEN`.
4. Subscribe to the `messages` webhook field.

---

## Deploy to Fly.io

```bash
# Install flyctl: https://fly.io/docs/hands-on/install-flyctl/
fly auth login

# First deploy (creates the app from fly.toml)
fly launch --no-deploy
fly secrets set OPENAI_API_KEY=sk-...
# Optional WhatsApp secrets:
# fly secrets set WHATSAPP_TOKEN=... WHATSAPP_PHONE_ID=... WEBHOOK_VERIFY_TOKEN=...
fly deploy
```

The app will be live at `https://dhamitee-chatbot.fly.dev` (or your chosen app name).

---

## Deploy with Docker (any host)

```bash
docker build -t dhamitee-chatbot .
docker run -p 8080:8080 --env-file .env dhamitee-chatbot
```

---

## Tech stack

- [FastAPI](https://fastapi.tiangolo.com/) — web framework
- [OpenAI Python SDK](https://github.com/openai/openai-python) — LLM calls
- [Uvicorn](https://www.uvicorn.org/) — ASGI server
- [python-dotenv](https://github.com/theskumar/python-dotenv) — env management

---

## License

MIT
