"""Sarvam STT (Saaras) and TTS (Bulbul). API key from env SARVAM_API_KEY."""
from __future__ import annotations

import base64
import os

import httpx

from ..interfaces import Transcript

BASE = "https://api.sarvam.ai"
LANG_CODE = {"mr": "mr-IN", "kn": "kn-IN", "hi": "hi-IN"}
CODE_LANG = {v: k for k, v in LANG_CODE.items()}
TTS_MODELS = ("bulbul:v3", "bulbul:v4-flash")


def _key(api_key: str | None) -> str:
    k = api_key or os.environ.get("SARVAM_API_KEY")
    if not k:
        raise RuntimeError("SARVAM_API_KEY is not set")
    return k


class SarvamSTT:
    """Input is 16 kHz mono WAV (see audio.to_wav_16k for WhatsApp OGG/Opus)."""

    def __init__(self, api_key: str | None = None, model: str = "saaras:v4",
                 client: httpx.Client | None = None):
        self._key, self.model = api_key, model
        self._c = client or httpx.Client(timeout=30)

    def transcribe(self, audio: bytes, language: str | None = None) -> Transcript:
        data = {"model": self.model}
        if language:
            data["language_code"] = LANG_CODE[language]
        r = self._c.post(f"{BASE}/speech-to-text", headers={"api-subscription-key": _key(self._key)},
                         files={"file": ("audio.wav", audio, "audio/wav")}, data=data)
        r.raise_for_status()
        j = r.json()
        return Transcript(j.get("transcript", ""), CODE_LANG.get(j.get("language_code") or ""))


class SarvamTTS:
    """Default: bulbul:v3 at 8000 Hz WAV (IVR/telephony). `for_whatsapp()` gives mp3 replies;
    model="bulbul:v4-flash" is the low-latency option."""

    def __init__(self, api_key: str | None = None, model: str = "bulbul:v3",
                 speaker: str | None = None, sample_rate: int = 8000, codec: str = "wav",
                 client: httpx.Client | None = None):
        if model not in TTS_MODELS:
            raise ValueError(f"unknown TTS model {model!r}; use one of {TTS_MODELS}")
        self._key, self.model, self.sample_rate, self.codec = api_key, model, sample_rate, codec
        self.speaker = speaker or os.environ.get("SARVAM_TTS_SPEAKER", "shubh")
        self._c = client or httpx.Client(timeout=30)

    @classmethod
    def for_whatsapp(cls, **kw) -> "SarvamTTS":
        return cls(sample_rate=kw.pop("sample_rate", 24000), codec="mp3", **kw)

    def synthesize(self, text: str, language: str) -> bytes:
        r = self._c.post(f"{BASE}/text-to-speech", headers={"api-subscription-key": _key(self._key)},
                         json={"text": text, "target_language_code": LANG_CODE[language],
                               "model": self.model, "speaker": self.speaker,
                               "speech_sample_rate": self.sample_rate, "output_audio_codec": self.codec})
        r.raise_for_status()
        return base64.b64decode(r.json()["audios"][0])
