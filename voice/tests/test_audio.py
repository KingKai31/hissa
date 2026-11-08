import shutil
import subprocess

import pytest

from hissa_voice.audio import AudioError, to_wav_16k
from hissa_voice.providers.mock import MockSTT, MockWhatsApp
from hissa_voice.whatsapp import MemoryAudioLog, WhatsAppHandler

PAYLOAD = {"entry": [{"changes": [{"value": {"messages": [
    {"from": "919999999999", "type": "audio", "audio": {"id": "m1"}}]}}]}]}


def test_missing_ffmpeg_clear_error(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _: None)
    with pytest.raises(AudioError, match="ffmpeg is not installed"):
        to_wav_16k(b"x")


def test_handler_skips_when_ffmpeg_missing(monkeypatch, caplog):
    monkeypatch.setattr(shutil, "which", lambda _: None)
    got = []
    h = WhatsAppHandler(MockSTT("x"), MockWhatsApp(b"ogg"), MemoryAudioLog(), lambda *a: got.append(a),
                        prepare_audio=to_wav_16k)
    assert h.handle(PAYLOAD) == 0 and not got
    assert "ffmpeg is not installed" in caplog.text


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_ogg_opus_to_16k_wav():
    ogg = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
                          "-c:a", "libopus", "-f", "ogg", "pipe:1"], capture_output=True, check=True).stdout
    wav = to_wav_16k(ogg)
    assert wav[:4] == b"RIFF" and wav[8:12] == b"WAVE"
    assert int.from_bytes(wav[24:28], "little") == 16000 and int.from_bytes(wav[22:24], "little") == 1
    with pytest.raises(AudioError, match="could not decode"):
        to_wav_16k(b"not audio")
