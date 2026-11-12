import base64
from pathlib import Path

import httpx
import metrics
import pytest

from hissa_voice.interfaces import IVR, STT, TTS
from hissa_voice.providers.janai_asha import JanAIAshaAdapter
from hissa_voice.providers.sarvam import SarvamSTT, SarvamTTS

SAMPLES = Path(__file__).parent.parent / "eval" / "samples"


def test_sarvam_with_mock_transport():
    def h(req):
        assert req.headers["api-subscription-key"] == "k"
        if req.url.path.endswith("speech-to-text"):
            return httpx.Response(200, json={"transcript": "नमस्कार", "language_code": "mr-IN"})
        return httpx.Response(200, json={"audios": [base64.b64encode(b"wav").decode()]})
    c = httpx.Client(transport=httpx.MockTransport(h))
    t = SarvamSTT("k", client=c).transcribe(b"a", "mr")
    assert (t.text, t.language) == ("नमस्कार", "mr")
    assert SarvamTTS("k", client=c).synthesize("x", "kn") == b"wav"


def test_sarvam_key_from_env_required(monkeypatch):
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    c = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200)))
    with pytest.raises(RuntimeError):
        SarvamTTS(client=c).synthesize("x", "hi")


def test_asha_stub_is_unimplemented():
    a = JanAIAshaAdapter()
    assert isinstance(a, STT) and isinstance(a, TTS) and isinstance(a, IVR)
    with pytest.raises(NotImplementedError):
        a.transcribe(b"")


def test_cer_wer():
    assert metrics.cer("abcd", "abcd") == 0 and metrics.cer("abcd", "abed") == 0.25
    assert metrics.wer("a b c d", "a x c d") == 0.25 and metrics.wer("", "") == 0
    assert metrics.cer("", "x") == 1.0


def test_readback_success_and_samples():
    assert metrics.readback_success(["रामचंद्र पाटील", "सुनीता"], ["रामचंद्र पाटील", "xyz"]) == 0.5
    ref = metrics._lines(SAMPLES / "ref.txt")
    hyp = metrics._lines(SAMPLES / "hyp.txt")
    assert 0 < metrics.corpus(ref, hyp, metrics.cer) < 0.1
    assert metrics.readback_success(ref, hyp) == pytest.approx(2 / 3)


def test_sarvam_models_and_params():
    import base64
    import json
    import httpx
    from hissa_voice.providers.sarvam import SarvamSTT, SarvamTTS
    seen = []

    def h(req):
        seen.append(req)
        if req.url.path.endswith("text-to-speech"):
            return httpx.Response(200, json={"audios": [base64.b64encode(b"x").decode()]})
        return httpx.Response(200, json={"transcript": "hi", "language_code": "hi-IN"})

    c = httpx.Client(transport=httpx.MockTransport(h))
    SarvamSTT("k", client=c).transcribe(b"w", "hi")
    assert b"saaras:v4" in seen[-1].content
    SarvamTTS("k", client=c).synthesize("x", "hi")
    j = json.loads(seen[-1].content)
    assert (j["model"], j["speech_sample_rate"], j["output_audio_codec"]) == ("bulbul:v3", 8000, "wav")
    SarvamTTS.for_whatsapp(api_key="k", client=c).synthesize("x", "hi")
    assert json.loads(seen[-1].content)["output_audio_codec"] == "mp3"
    SarvamTTS("k", model="bulbul:v4-flash", client=c)
