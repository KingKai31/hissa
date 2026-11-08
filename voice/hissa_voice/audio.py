"""Audio prep: WhatsApp voice notes are OGG/Opus; STT wants 16 kHz mono WAV. Needs ffmpeg on PATH."""
from __future__ import annotations

import shutil
import subprocess


class AudioError(RuntimeError):
    pass


def to_wav_16k(audio: bytes, ffmpeg: str | None = None, timeout: float = 30.0) -> bytes:
    exe = ffmpeg or shutil.which("ffmpeg")
    if not exe:
        raise AudioError("ffmpeg is not installed or not on PATH; cannot transcode WhatsApp OGG/Opus "
                         "to 16 kHz WAV, so the voice note is skipped")
    try:
        p = subprocess.run([exe, "-hide_banner", "-loglevel", "error", "-i", "pipe:0",
                            "-ac", "1", "-ar", "16000", "-f", "wav", "pipe:1"],
                           input=audio, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        raise AudioError("ffmpeg timed out transcoding the voice note") from e
    if p.returncode != 0 or not p.stdout:
        raise AudioError("ffmpeg could not decode the voice note: " + p.stderr.decode(errors="replace")[:200])
    return p.stdout
