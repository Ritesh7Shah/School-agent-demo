"""
Minimal WhatsApp Business Cloud API client for this standalone demo.

This is intentionally self-contained so `school-chatbot-demo/` can be moved
without relying on the main repository's `whatsapp_api.py`.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import requests


class WhatsAppAPI:
    API_VERSION = "v21.0"
    BASE_URL = "https://graph.facebook.com"

    def __init__(self, phone_id: str, access_token: str):
        if not phone_id or not access_token:
            raise ValueError("WhatsApp credentials missing: phone_id and access_token required")

        self.phone_id = phone_id
        self.token = access_token
        self.api_url = f"{self.BASE_URL}/{self.API_VERSION}/{phone_id}/messages"

    def _clean_phone_number(self, phone: str) -> str:
        phone = phone.replace("whatsapp:", "").replace("+", "").replace("-", "").replace(" ", "").strip()
        return phone

    def _make_request(self, payload: Dict[str, Any], timeout: int = 10) -> Optional[Dict[str, Any]]:
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
        }
        try:
            response = requests.post(self.api_url, json=payload, headers=headers, timeout=timeout)

            if response.status_code == 200:
                return response.json()

            # Best-effort error message (Meta responses vary).
            try:
                error_data = response.json()
                error_msg = error_data.get("error", {}).get("message", "Unknown error")
            except Exception:
                error_msg = response.text[:500] if response.text else "Unknown error"

            print(f"❌ WhatsApp API error ({response.status_code}): {error_msg}")
            return None
        except requests.exceptions.Timeout:
            print(f"❌ WhatsApp API timeout after {timeout}s")
            return None
        except Exception as e:
            print(f"❌ WhatsApp request error: {e}")
            return None

    def send_text(self, to_number: str, text: str, preview_url: bool = False) -> bool:
        to_number = self._clean_phone_number(to_number)

        # WhatsApp has limits; keep behavior simple and safe.
        if len(text) > 4096:
            text = text[:4093] + "..."

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to_number,
            "type": "text",
            "text": {"preview_url": preview_url, "body": text},
        }

        result = self._make_request(payload)
        return bool(result)


def parse_webhook_payload(payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Parse incoming WhatsApp webhook payload (Meta Cloud API).

    Returns a normalized dict with keys used by `school-chatbot-demo/app/main.py`.
    """
    try:
        entry = payload.get("entry", [{}])[0]
        changes = entry.get("changes", [{}])[0]
        value = changes.get("value", {})
        messages = value.get("messages", [])

        if not messages:
            return None

        msg = messages[0]

        metadata = value.get("metadata", {})
        phone_number_id = metadata.get("phone_number_id", "")

        result: Dict[str, Any] = {
            "from": msg.get("from", ""),
            "message_id": msg.get("id", ""),
            "timestamp": msg.get("timestamp", ""),
            "type": msg.get("type", ""),
            "body": "",
            "media_id": None,
            "interactive_reply": None,
            "interactive_reply_id": None,
            "phone_number_id": phone_number_id,
        }

        if msg["type"] == "text":
            result["body"] = msg.get("text", {}).get("body", "")

        elif msg["type"] == "interactive":
            interactive = msg.get("interactive", {})
            if interactive.get("type") == "button_reply":
                button_reply = interactive.get("button_reply", {})
                result["interactive_reply_id"] = button_reply.get("id", "")
                result["interactive_reply"] = button_reply.get("title", "")
                result["body"] = button_reply.get("title", "")

            elif interactive.get("type") == "list_reply":
                list_reply = interactive.get("list_reply", {})
                result["interactive_reply_id"] = list_reply.get("id", "")
                result["interactive_reply"] = list_reply.get("title", "")
                result["body"] = list_reply.get("title", "")

        elif msg["type"] in ["image", "document", "audio", "video"]:
            result["media_id"] = msg.get(msg["type"], {}).get("id", "")
            result["body"] = msg.get(msg["type"], {}).get("caption", "")

        return result
    except Exception as e:
        print(f"❌ Webhook parse error: {e}")
        return None

