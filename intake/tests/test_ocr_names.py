import asyncio
import json

import httpx
import pytest

from hissa_intake import MockOcr, OcrBlock, SarvamVisionOcr, match_names, parse_mh, reconcile
from hissa_intake.ocr import OcrField, OcrResult

REC = parse_mh.parse_text(
    "Survey No: 45\nHissa No: 2A\nVillage: Testgaon\nOwner: Ramchandra Patil\nVerification No: 1234 5678 9012 3456"
)


def _blocks():
    return [
        OcrBlock(text="Survey No: 45", bbox=(1, 2, 30, 8), confidence=0.97),
        OcrBlock(text="Hissa No: 3", bbox=(1, 10, 30, 16), confidence=0.91),  # conflicts
        OcrBlock(text="Village: Testgaon", bbox=(1, 18, 40, 24), confidence=0.5),
        OcrBlock(text="Owner: Ramchandra Patil", bbox=(1, 26, 60, 32), confidence=0.8),
        OcrBlock(text="Mutation No: 77", bbox=(1, 34, 30, 40), confidence=0.9),  # no digital value
    ]


def test_ocr_all_proposed_with_coords():
    res = asyncio.run(MockOcr(_blocks()).extract("x.pdf"))
    assert res.fields and all(f.status == "proposed" and f.confirmed_by is None for f in res.fields)
    assert all(len(f.bbox) == 4 and 0 <= f.confidence <= 1 for f in res.fields)


def test_confirmed_only_on_digital_match_or_human():
    res = reconcile(asyncio.run(MockOcr(_blocks()).extract("x")), REC)
    by = {f.name: f for f in res.fields}
    assert by["survey_no"].status == "confirmed" and by["survey_no"].confirmed_by == "digital_record"
    assert by["village"].status == "confirmed"  # matches even at low confidence
    assert by["owner"].status == "confirmed"
    assert by["hissa_no"].status == "proposed" and by["hissa_no"].note == "conflicts_with_digital_record"
    assert by["mutation"].status == "proposed"  # nothing to confirm against: never auto-accept
    res2 = reconcile(res, REC, human_confirmed={"hissa_no", "mutation"})
    by2 = {f.name: f for f in res2.fields}
    assert by2["hissa_no"].confirmed_by == "human" and by2["mutation"].confirmed_by == "human"


def test_reconcile_resets_forged_confirmed_status():
    f = OcrField(name="hissa_no", value="9", confidence=0.99, bbox=(0, 0, 1, 1), status="confirmed", confirmed_by="human")
    out = reconcile(OcrResult(fields=[f]), REC)
    assert out.fields[0].status == "proposed"


def test_sarvam_flow_digitise_poll_download(tmp_path, monkeypatch):
    calls = []
    polls = {"n": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append((req.method, req.url.path))
        assert req.headers.get("api-subscription-key") == "test-key" or req.url.host == "blob.test"
        p = req.url.path
        if p == "/doc-digitization/job/v1":
            return httpx.Response(200, json={"job_id": "j1"})
        if p.endswith("/upload-files"):
            return httpx.Response(200, json={"upload_urls": {"doc.pdf": {"file_url": "https://blob.test/up"}}})
        if req.url.host == "blob.test" and req.method == "PUT":
            return httpx.Response(201)
        if p.endswith("/start"):
            return httpx.Response(200, json={})
        if p.endswith("/status"):
            polls["n"] += 1
            return httpx.Response(200, json={"job_state": "Running" if polls["n"] < 2 else "Completed"})
        if p.endswith("/download-files"):
            return httpx.Response(200, json={"download_urls": {"out.json": {"file_url": "https://blob.test/down"}}})
        if p == "/down":
            blocks = [{"text": "Survey No: 45", "bbox": [1, 2, 3, 4], "confidence": 0.9}]
            return httpx.Response(200, content=json.dumps({"blocks": blocks}))
        return httpx.Response(404)

    pdf = tmp_path / "doc.pdf"
    pdf.write_bytes(b"%PDF-synthetic")
    client = httpx.AsyncClient(base_url="https://api.sarvam.ai", transport=httpx.MockTransport(handler))
    ocr = SarvamVisionOcr(api_key="test-key", client=client, poll_interval=0)
    res = asyncio.run(ocr.extract(pdf))
    assert polls["n"] == 2 and res.fields[0].name == "survey_no" and res.fields[0].status == "proposed"
    assert [m for m, _ in calls][:2] == ["POST", "POST"]


def test_sarvam_requires_env_key(monkeypatch):
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    with pytest.raises(RuntimeError):
        asyncio.run(SarvamVisionOcr().extract("x.pdf"))


@pytest.mark.parametrize(
    "a,b",
    [
        ("रामचंद्र पाटील", "Ramchandra Patil"),
        ("ರಾಮಚಂದ್ರ ಪಾಟೀಲ", "Ramachandra Patil"),
        ("Shri Ramchandra Patil", "Patil Ramchandra"),
        ("सुनीता देशमुख", "Sunita Deshmukh"),
        ("Ramchandra Patil", "Ramachandra Patil"),
    ],
)
def test_name_match_same_person(a, b):
    m = match_names(a, b)
    assert m.score >= 85 and m.auto_merge is False and m.reason


@pytest.mark.parametrize(
    "a,b",
    [
        ("Ramchandra Patil", "Sunita Deshmukh"),
        ("रामचंद्र पाटील", "Suresh Kulkarni"),
        ("ಮಲ್ಲಪ್ಪ ಹೊಸಮನಿ", "Ramchandra Patil"),
    ],
)
def test_name_match_different_people(a, b):
    m = match_names(a, b)
    assert m.score < 70 and m.auto_merge is False


def test_name_match_empty():
    assert match_names("", "Ram").score == 0
