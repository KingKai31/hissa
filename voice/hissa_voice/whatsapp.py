"""WhatsApp Cloud API webhook: signature check, voice note -> STT -> text.

Audio is never stored: only a sha256 hash plus a 30-day TTL flag.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import time
from dataclasses import dataclass, field
from typing import Callable, Optional

from .audio import AudioError
from .interfaces import STT, TTS, WhatsApp
from .safety import is_sensitive_digits

TTL_SECONDS = 30 * 24 * 3600
log = logging.getLogger("hissa_voice")


def verify_signature(app_secret: str, body: bytes, header: str | None) -> bool:
    if not header or not header.startswith("sha256="):
        return False
    mac = hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(mac, header[7:])


@dataclass(frozen=True)
class AudioRecord:
    audio_sha256: str
    sender_hash: str
    expires_at: float  # TTL flag: purge any derived metadata after this time


@dataclass
class MemoryAudioLog:
    records: list[AudioRecord] = field(default_factory=list)

    def add(self, r: AudioRecord) -> None:
        self.records.append(r)


@dataclass
class WhatsAppHandler:
    stt: STT
    wa: WhatsApp
    log: MemoryAudioLog
    on_text: Callable[[str, str, Optional[str]], None]  # (sender_hash, text, lang)
    tts: Optional[TTS] = None
    prepare_audio: Optional[Callable[[bytes], bytes]] = None  # e.g. audio.to_wav_16k
    now: Callable[[], float] = time.time

    def handle(self, payload: dict) -> int:
        n = 0
        for entry in payload.get("entry", []):
            for ch in entry.get("changes", []):
                for m in ch.get("value", {}).get("messages", []):
                    if m.get("type") == "audio" and self._voice(m):
                        n += 1
        return n

    def _voice(self, m: dict) -> bool:
        sender = m["from"]
        sender_hash = hashlib.sha256(sender.encode()).hexdigest()
        audio = self.wa.download_media(m["audio"]["id"])
        self.log.add(AudioRecord(hashlib.sha256(audio).hexdigest(), sender_hash,
                                 self.now() + TTL_SECONDS))
        if self.prepare_audio:
            try:
                audio = self.prepare_audio(audio)
            except AudioError as e:
                log.error("voice note skipped: %s", e)
                return False
        tr = self.stt.transcribe(audio)
        lang = tr.language or "hi"
        if is_sensitive_digits(tr.text):
            # drop transcript entirely: never forward, echo or store ID/OTP-shaped digits
            self.wa.send_template(sender, "voice_sensitive_rejected", lang, [])
            return False
        self.on_text(sender_hash, tr.text, tr.language)
        self.wa.send_template(sender, "voice_received", lang, [tr.text])
        if self.tts:
            self.wa.send_audio(sender, self.tts.synthesize(tr.text, lang))
        return True
