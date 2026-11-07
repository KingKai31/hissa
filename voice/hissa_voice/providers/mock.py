"""In-memory mocks for tests."""
from __future__ import annotations

from ..interfaces import Transcript


class MockSTT:
    def __init__(self, text: str = "", language: str | None = "mr"):
        self.text, self.language, self.calls = text, language, []

    def transcribe(self, audio: bytes, language: str | None = None) -> Transcript:
        self.calls.append(audio)
        return Transcript(self.text, self.language)


class MockTTS:
    def __init__(self):
        self.spoken: list[tuple[str, str]] = []

    def synthesize(self, text: str, language: str) -> bytes:
        self.spoken.append((text, language))
        return f"audio:{language}:{text}".encode()


class MockIVR:
    def __init__(self):
        self.played, self.hung, self.callbacks = [], [], []

    def play(self, call_id, audio): self.played.append((call_id, audio))
    def hangup(self, call_id): self.hung.append(call_id)
    def place_callback(self, callback_id, phone): self.callbacks.append((callback_id, phone))


class MockWhatsApp:
    def __init__(self, media: bytes = b"voice-bytes"):
        self.media, self.templates, self.audio = media, [], []

    def download_media(self, media_id): return self.media

    def send_template(self, to, template, language, params):
        self.templates.append((to, template, language, list(params)))

    def send_audio(self, to, audio): self.audio.append((to, audio))
