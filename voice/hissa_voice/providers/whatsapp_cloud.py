"""WhatsApp Cloud API client (media download, template + audio send). Not verified against the live API."""
from __future__ import annotations

import os
from typing import Sequence

import httpx

GRAPH = "https://graph.facebook.com/v20.0"


class CloudWhatsApp:
    def __init__(self, token: str | None = None, phone_id: str | None = None,
                 client: httpx.Client | None = None):
        self._token = token or os.environ.get("WHATSAPP_TOKEN", "")
        self._phone = phone_id or os.environ.get("WHATSAPP_PHONE_ID", "")
        self._c = client or httpx.Client(timeout=30)

    def _h(self) -> dict:
        if not self._token:
            raise RuntimeError("WHATSAPP_TOKEN is not set")
        return {"Authorization": f"Bearer {self._token}"}

    def download_media(self, media_id: str) -> bytes:
        meta = self._c.get(f"{GRAPH}/{media_id}", headers=self._h())
        meta.raise_for_status()
        r = self._c.get(meta.json()["url"], headers=self._h())
        r.raise_for_status()
        return r.content

    def _send(self, body: dict) -> None:
        r = self._c.post(f"{GRAPH}/{self._phone}/messages", headers=self._h(), json=body)
        r.raise_for_status()

    def send_template(self, to: str, template: str, language: str, params: Sequence[str]) -> None:
        comp = [{"type": "body", "parameters": [{"type": "text", "text": p} for p in params]}] if params else []
        self._send({"messaging_product": "whatsapp", "to": to, "type": "template",
                    "template": {"name": template, "language": {"code": language}, "components": comp}})

    def send_audio(self, to: str, audio: bytes) -> None:
        up = self._c.post(f"{GRAPH}/{self._phone}/media", headers=self._h(),
                          data={"messaging_product": "whatsapp", "type": "audio/mpeg"},
                          files={"file": ("reply.mp3", audio, "audio/mpeg")})
        up.raise_for_status()
        self._send({"messaging_product": "whatsapp", "to": to, "type": "audio", "audio": {"id": up.json()["id"]}})
