"""School demo chatbot — FastAPI, no CRM/calendar."""
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

from typing import Any, Dict, List
import os
import traceback

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from app.chat_agent import run_chat_turn
from whatsapp_api import WhatsAppAPI, parse_webhook_payload

# In-memory conversation (demo: single session)
_conversation_messages: List[Dict[str, str]] = []

app = FastAPI(title="Dhamitee Christian School — Matero Assistant")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

_WHATSAPP_HISTORIES: Dict[str, List[Dict[str, str]]] = {}
_WHATSAPP_MAX_HISTORY = 50


def _get_whatsapp_api() -> WhatsAppAPI | None:
    """
    Initialize WhatsApp client from env vars.
    This demo assumes a single WhatsApp Business phone number.
    """
    token = os.getenv("WHATSAPP_TOKEN")
    phone_id = os.getenv("WHATSAPP_PHONE_ID")
    if not token or not phone_id:
        return None
    try:
        return WhatsAppAPI(phone_id=phone_id, access_token=token)
    except Exception as e:
        print(f"❌ Failed to initialize WhatsApp client: {e}")
        return None


_whatsapp_api: WhatsAppAPI | None = _get_whatsapp_api()


class ChatIn(BaseModel):
    text: str


class ChatOut(BaseModel):
    message: str


@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/chat", response_model=ChatOut)
async def chat(body: ChatIn):
    text = (body.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Empty message")

    global _conversation_messages
    reply_text, new_history = run_chat_turn(text, _conversation_messages)
    _conversation_messages = new_history[-50:]
    return ChatOut(message=reply_text)


@app.post("/api/reset")
async def reset():
    global _conversation_messages
    _conversation_messages.clear()
    return {"ok": True}


@app.get("/webhook")
async def verify_webhook(request: Request):
    """
    Meta webhook verification (GET /webhook?hub.mode=subscribe&hub.verify_token=...&hub.challenge=...)
    """
    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge")

    expected = os.getenv("WEBHOOK_VERIFY_TOKEN")
    if mode == "subscribe" and token and expected and token == expected:
        print("✅ WhatsApp webhook verified")
        return PlainTextResponse(challenge or "")

    return PlainTextResponse("Forbidden", status_code=403)


def _handle_whatsapp_message(from_number: str, text: str) -> None:
    """
    Send WhatsApp reply using the same chat agent as the web demo.
    Uses per-sender in-memory conversation history.
    """
    global _WHATSAPP_HISTORIES

    if not _whatsapp_api:
        print("❌ WhatsApp client not initialized (missing WHATSAPP_TOKEN / WHATSAPP_PHONE_ID).")
        return

    try:
        history = _WHATSAPP_HISTORIES.get(from_number, [])
        reply_text, new_history = run_chat_turn(text, history)
        _WHATSAPP_HISTORIES[from_number] = new_history[-_WHATSAPP_MAX_HISTORY :]

        ok = _whatsapp_api.send_text(from_number, reply_text)
        if not ok:
            print(f"❌ Failed to send WhatsApp reply to ...{from_number[-4:]}")
    except Exception:
        traceback.print_exc()
        fallback = "Sorry, something went wrong. Please try again."
        try:
            _whatsapp_api.send_text(from_number, fallback)
        except Exception:
            pass


@app.post("/webhook")
async def webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Receive WhatsApp messages and process with the demo chat agent.
    """
    payload = await request.json()
    parsed = parse_webhook_payload(payload)

    if not parsed or not parsed.get("from") or not parsed.get("body"):
        return {"status": "ignored"}

    from_number = str(parsed["from"])
    text = (parsed.get("body") or "").strip()
    interactive_reply_id = parsed.get("interactive_reply_id")

    # If user clicked a button/list, treat ID as the "message text".
    if interactive_reply_id:
        text = str(interactive_reply_id).strip()

    if not text:
        return {"status": "ignored"}

    background_tasks.add_task(_handle_whatsapp_message, from_number, text)
    return {"status": "queued"}


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
