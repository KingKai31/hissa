"""Sarvam STT (Saaras) and TTS (Bulbul). API key from env SARVAM_API_KEY."""
from __future__ import annotations

import base64
import os

import httpx

from ..interfaces import Transcript

BASE = "https://api.sarvam.ai"
LANG_CODE = {"mr": "mr-IN", "kn": "kn-IN", "hi": "hi-IN"}
CODE_LANG = {v: k for k, v in LANG_CODE.items()}


def _key(api_key: str | None) -> str:
    k = api_key or os.environ.get("SARVAM_API_KEY")
    if not k:
        raise RuntimeError("SARVAM_API_KEY is not set")
    return k


class SarvamSTT:
    def __init__(self, api_key: str | None = None, model: str = "saaras:v2.5",
                 client: httpx.Client | None = None):
        self._key, self.model = api_key, model
        self._c = client or httpx.Client(timeout=30)

    def transcribe(self, audio: bytes, language: str | None = None) -> Transcript:
        data = {"model": self.model}
        if language:
            data["language_code"] = LANG_CODE[language]
        r = self._c.post(f"{BASE}/speech-to-text", headers={"api-subscription-key": _key(self._key)},
                         files={"file": ("audio.ogg", audio)}, data=data)
        r.raise_for_status()
        j = r.json()
        return Transcript(j.get("transcript", ""), CODE_LANG.get(j.get("language_code") or ""))


class SarvamTTS:
    def __init__(self, api_key: str | None = None, model: str = "bulbul:v2",
                 speaker: str = "anushka", client: httpx.Client | None = None):
        self._key, self.model, self.speaker = api_key, model, speaker
        self._c = client or httpx.Client(timeout=30)

    def synthesize(self, text: str, language: str) -> bytes:
        r = self._c.post(f"{BASE}/text-to-speech", headers={"api-subscription-key": _key(self._key)},
                         json={"text": text, "target_language_code": LANG_CODE[language],
                               "model": self.model, "speaker": self.speaker})
        r.raise_for_status()
        return base64.b64decode(r.json()["audios"][0])
