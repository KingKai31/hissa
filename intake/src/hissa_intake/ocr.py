"""OCR adapters. Every OCR field is PROPOSED; only `reconcile` can confirm (digital match or human)."""
from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Literal, Protocol

import httpx
from pydantic import BaseModel, Field

from . import parse_ka, parse_mh
from .common import match_label, norm_digits
from .models import Jurisdiction, LandRecord
from .names import match_names

BASE_URL = "https://api.sarvam.ai"
# Assumed Sarvam Document Intelligence job API (create -> upload -> start -> poll -> download); verify vs live docs.
EP_JOB = "/doc-digitization/job/v1"


class OcrField(BaseModel):
    name: str
    value: str
    confidence: float = Field(ge=0, le=1)
    page: int = 1
    bbox: tuple[float, float, float, float]  # crop coordinates x0,y0,x1,y1
    status: Literal["proposed", "confirmed"] = "proposed"
    confirmed_by: Literal["digital_record", "human"] | None = None
    note: str | None = None


class OcrBlock(BaseModel):
    text: str
    bbox: tuple[float, float, float, float]
    confidence: float = Field(ge=0, le=1)
    page: int = 1


class OcrResult(BaseModel):
    fields: list[OcrField]


class OcrAdapter(Protocol):
    async def extract(self, path: str | Path) -> OcrResult: ...


def fields_from_blocks(blocks: list[OcrBlock], jurisdiction: Jurisdiction) -> OcrResult:
    table = (parse_mh if jurisdiction == Jurisdiction.MH else parse_ka).LABELS
    out = []
    for b in blocks:
        for line in norm_digits(b.text).splitlines():
            r = match_label(line, table)
            if r:
                out.append(OcrField(name=r[0], value=r[1], confidence=b.confidence, page=b.page, bbox=b.bbox))
    return OcrResult(fields=out)  # always "proposed"


class MockOcr:
    def __init__(self, blocks: list[OcrBlock], jurisdiction: Jurisdiction = Jurisdiction.MH):
        self.blocks, self.j = blocks, jurisdiction

    async def extract(self, path: str | Path) -> OcrResult:
        return fields_from_blocks(self.blocks, self.j)


class SarvamVisionOcr:
    def __init__(
        self,
        jurisdiction: Jurisdiction = Jurisdiction.MH,
        language: str = "mr-IN",
        api_key: str | None = None,
        client: httpx.AsyncClient | None = None,
        poll_interval: float = 2.0,
        max_polls: int = 60,
    ):
        self.key = api_key or os.environ.get("SARVAM_API_KEY", "")
        self.j, self.lang = jurisdiction, language
        self.client = client or httpx.AsyncClient(base_url=BASE_URL, timeout=60)
        self.poll_interval, self.max_polls = poll_interval, max_polls

    def _h(self) -> dict[str, str]:
        if not self.key:
            raise RuntimeError("SARVAM_API_KEY not set")
        return {"api-subscription-key": self.key}

    async def extract(self, path: str | Path) -> OcrResult:
        p = Path(path)
        c, h = self.client, self._h()
        r = await c.post(EP_JOB, headers=h, json={"job_parameters": {"language": self.lang, "output_format": "json"}})
        r.raise_for_status()
        job = r.json()["job_id"]
        r = await c.post(f"{EP_JOB}/upload-files", headers=h, json={"job_id": job, "files": [p.name]})
        r.raise_for_status()
        url = r.json()["upload_urls"][p.name]["file_url"]
        (await c.put(url, content=p.read_bytes(), headers={"x-ms-blob-type": "BlockBlob"})).raise_for_status()
        (await c.post(f"{EP_JOB}/{job}/start", headers=h)).raise_for_status()
        for _ in range(self.max_polls):
            r = await c.get(f"{EP_JOB}/{job}/status", headers=h)
            r.raise_for_status()
            state = r.json().get("job_state", "")
            if state in ("Completed", "PartiallyCompleted"):
                break
            if state == "Failed":
                raise RuntimeError("sarvam job failed")
            await asyncio.sleep(self.poll_interval)
        else:
            raise TimeoutError("sarvam job did not finish")
        r = await c.post(f"{EP_JOB}/{job}/download-files", headers=h)
        r.raise_for_status()
        dl = next(iter(r.json()["download_urls"].values()))["file_url"]
        data = (await c.get(dl)).json()
        blocks = [OcrBlock(**b) for b in data.get("blocks", [])]
        return fields_from_blocks(blocks, self.j)


_DIGITAL = {"district", "taluka", "village", "survey_no", "hissa_no", "khata_no", "verification"}


def _norm(v: str) -> str:
    return "".join(norm_digits(v).split()).lower()


def reconcile(ocr: OcrResult, record: LandRecord, human_confirmed: set[str] | None = None) -> OcrResult:
    """Confirm a proposed field only if it equals the digital record or a human confirmed it by field name."""
    human = human_confirmed or set()
    out = []
    for f in ocr.fields:
        f = f.model_copy(update={"status": "proposed", "confirmed_by": None})
        dv = {
            "owner": record.owners,
            "rights": record.other_rights,
            "mutation": record.mutation_numbers,
            "area": [record.area.raw] if record.area else [],
            "verification": [record.verification_no] if record.verification_no else [],
        }.get(f.name, [getattr(record, f.name, None)] if f.name in _DIGITAL else [])
        dv = [x for x in dv if x]
        if f.name == "owner":
            ok = any(match_names(f.value, o).score == 100 for o in dv)
        else:
            ok = any(_norm(f.value) == _norm(x) for x in dv)
        if ok:
            f.status, f.confirmed_by = "confirmed", "digital_record"
        elif f.name in human:
            f.status, f.confirmed_by = "confirmed", "human"
        elif dv:
            f.note = "conflicts_with_digital_record"
        out.append(f)
    return OcrResult(fields=out)
