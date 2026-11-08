"""Mounts the voice router. The WhatsApp app secret / verify token come from env; when unset, random
throwaway values are used so the webhook rejects every request rather than accepting unsigned ones."""
from __future__ import annotations

import logging
import os
import secrets

from . import paths  # noqa: F401

from hissa_voice.audio import to_wav_16k  # noqa: E402
from hissa_voice.providers.sarvam import SarvamSTT, SarvamTTS  # noqa: E402
from hissa_voice.providers.whatsapp_cloud import CloudWhatsApp  # noqa: E402
from hissa_voice.router import build_router  # noqa: E402
from hissa_voice.whatsapp import MemoryAudioLog, WhatsAppHandler  # noqa: E402

log = logging.getLogger("hissa_voice")


def _on_text(sender_hash: str, text: str, lang) -> None:
    # Transcripts are not stored or logged (may hold personal data); only the fact of receipt.
    log.info("voice note transcribed sender=%s lang=%s chars=%d", sender_hash[:8], lang, len(text))


def voice_router():
    handler = WhatsAppHandler(
        stt=SarvamSTT(), wa=CloudWhatsApp(), log=MemoryAudioLog(), on_text=_on_text,
        tts=SarvamTTS.for_whatsapp(), prepare_audio=to_wav_16k)
    app_secret = os.environ.get("WHATSAPP_APP_SECRET") or secrets.token_hex(32)
    verify_token = os.environ.get("WHATSAPP_VERIFY_TOKEN") or secrets.token_hex(32)
    return build_router(handler, app_secret, verify_token)
