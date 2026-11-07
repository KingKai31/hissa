import hashlib
import hmac
import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from hissa_voice.providers.mock import MockSTT, MockTTS, MockWhatsApp
from hissa_voice.router import build_router
from hissa_voice.whatsapp import TTL_SECONDS, MemoryAudioLog, WhatsAppHandler, verify_signature

SECRET = "s3cret"
PAYLOAD = {"entry": [{"changes": [{"value": {"messages": [
    {"from": "919999999999", "type": "audio", "audio": {"id": "m1"}}]}}]}]}


def setup(text="सर्वे नंबर तपासा", tts=None):
    got, wa, log = [], MockWhatsApp(b"abc"), MemoryAudioLog()
    h = WhatsAppHandler(MockSTT(text), wa, log, lambda *a: got.append(a), tts=tts, now=lambda: 1000.0)
    app = FastAPI()
    app.include_router(build_router(h, SECRET, "vt"))
    return TestClient(app), got, wa, log


def sign(body):
    return "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()


def post(c, payload=PAYLOAD, sig=None):
    body = json.dumps(payload).encode()
    return c.post("/voice/whatsapp/webhook", content=body,
                  headers={"x-hub-signature-256": sig or sign(body)})


def test_signature_unit():
    assert verify_signature(SECRET, b"x", sign(b"x"))
    assert not verify_signature(SECRET, b"x", "sha256=00")
    assert not verify_signature(SECRET, b"x", None)


def test_bad_signature_rejected():
    c, got, wa, _ = setup()
    assert post(c, sig="sha256=bad").status_code == 403
    assert not got and not wa.templates


def test_voice_note_to_text_hash_ttl():
    c, got, wa, log = setup(tts=MockTTS())
    assert post(c).json() == {"handled": 1}
    assert got[0][1] == "सर्वे नंबर तपासा"
    r = log.records[0]
    assert r.audio_sha256 == hashlib.sha256(b"abc").hexdigest()
    assert r.expires_at == 1000.0 + TTL_SECONDS and "919999999999" not in repr(r)
    assert wa.templates[0][1] == "voice_received" and len(wa.audio) == 1


def test_sensitive_transcript_dropped():
    c, got, wa, _ = setup(text="my number is 1234 5678 9012")
    assert post(c).json() == {"handled": 0}
    assert not got and wa.templates[0][1] == "voice_sensitive_rejected"
    assert "9012" not in repr(wa.templates)


def test_verify_challenge():
    c, *_ = setup()
    q = "/voice/whatsapp/webhook?hub.mode=subscribe&hub.challenge=42&hub.verify_token="
    assert c.get(q + "vt").json() == 42
    assert c.get(q + "no").status_code == 403
