"""FastAPI router the backend can mount: app.include_router(build_router(handler, ...))."""
from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException, Query, Request

from .whatsapp import WhatsAppHandler, verify_signature


def build_router(handler: WhatsAppHandler, app_secret: str, verify_token: str) -> APIRouter:
    r = APIRouter(prefix="/voice")

    @r.get("/whatsapp/webhook")
    def challenge(mode: str = Query(alias="hub.mode", default=""),
                  token: str = Query(alias="hub.verify_token", default=""),
                  chal: str = Query(alias="hub.challenge", default="")):
        if mode == "subscribe" and token == verify_token:
            return int(chal) if chal.isdigit() else chal
        raise HTTPException(403, "bad verify token")

    @r.post("/whatsapp/webhook")
    async def receive(req: Request):
        body = await req.body()
        if not verify_signature(app_secret, body, req.headers.get("x-hub-signature-256")):
            raise HTTPException(403, "bad signature")
        try:
            payload = json.loads(body)
        except ValueError:
            raise HTTPException(400, "bad json")
        return {"handled": handler.handle(payload)}

    return r
