"""JanAI/Asha adapter SLOT. Intentionally unimplemented: no fake calls.

Wire the real Asha API here when credentials/contract exist; keep the interfaces in
hissa_voice.interfaces unchanged.
"""
from __future__ import annotations

from ..interfaces import Transcript


class JanAIAshaAdapter:
    """Implements STT + TTS + IVR once the provider contract is available."""

    def _na(self):
        raise NotImplementedError("JanAI/Asha adapter not implemented yet")

    def transcribe(self, audio: bytes, language: str | None = None) -> Transcript:
        self._na()

    def synthesize(self, text: str, language: str) -> bytes:
        self._na()

    def play(self, call_id: str, audio: bytes) -> None:
        self._na()

    def hangup(self, call_id: str) -> None:
        self._na()

    def place_callback(self, callback_id: str, phone: str) -> None:
        self._na()
