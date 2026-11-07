"""Provider-agnostic interfaces. Implementations live in hissa_voice.providers."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, Sequence, runtime_checkable

LANGS = ("mr", "kn", "hi")


@dataclass(frozen=True)
class Transcript:
    text: str
    language: str | None = None


@runtime_checkable
class STT(Protocol):
    def transcribe(self, audio: bytes, language: str | None = None) -> Transcript: ...


@runtime_checkable
class TTS(Protocol):
    def synthesize(self, text: str, language: str) -> bytes: ...


@runtime_checkable
class IVR(Protocol):
    """Telephony provider. Outbound calls only via callback_id of a requested callback."""

    def play(self, call_id: str, audio: bytes) -> None: ...
    def hangup(self, call_id: str) -> None: ...
    def place_callback(self, callback_id: str, phone: str) -> None: ...


@runtime_checkable
class WhatsApp(Protocol):
    def download_media(self, media_id: str) -> bytes: ...
    def send_template(self, to: str, template: str, language: str, params: Sequence[str]) -> None: ...
    def send_audio(self, to: str, audio: bytes) -> None: ...
