"""Real adapters: registry_lookup -> hissa_intake; stall_codes / packet_render / consent_status -> the
backend API (hissa_case, hissa_packets and the consents route live behind it)."""
from __future__ import annotations

import asyncio
import base64
import binascii
import os
import re
from pathlib import Path
from typing import Any, Optional, Protocol

import httpx

from .schemas import (FigureOut, GateUnmet, SharesResult, ConsentItem, ConsentStatusResult, PacketResult, RegistryQuery, RegistryRecord,
                      StallCodeItem, StallCodesResult, ToolError, TransitionInput, TransitionResult,
                      ValueBandInput, ValueBandResult)


class RegistryBackend(Protocol):
    async def lookup(self, q: RegistryQuery) -> RegistryRecord: ...


def _norm(v: Optional[str]) -> str:
    return re.sub(r"[\s./-]+", "", v or "").lower()


def _nf(source: str) -> RegistryRecord:
    return RegistryRecord(status="not_found", verification=None, area_ha=None, land_use=None,
                          encumbrances=[], owners=[], source=source)


def trust_roots_from_env() -> Optional[list]:
    """Govt signing trust roots (PEM/DER certs) from HISSA_TRUST_ROOTS_DIR. None => signed PDFs stay unverified."""
    d = os.environ.get("HISSA_TRUST_ROOTS_DIR")
    if not d or not Path(d).is_dir():
        return None
    from asn1crypto import pem, x509
    roots = []
    for f in sorted(Path(d).iterdir()):
        if f.suffix.lower() in (".pem", ".crt", ".cer", ".der"):
            raw = f.read_bytes()
            roots.append(x509.Certificate.load(pem.unarmor(raw)[2] if pem.detect(raw) else raw))
    return roots or None


class IntakeRegistry:
    """Parses and verifies a supplied land-record document with hissa_intake (no live govt calls)."""

    async def lookup(self, q: RegistryQuery) -> RegistryRecord:
        from hissa_intake import verify_detailed
        from hissa_intake import parse_ka, parse_mh
        parser = parse_mh if q.state == "MH" else parse_ka
        try:
            if q.document_b64:
                raw = base64.b64decode(q.document_b64, validate=True)
                # pyHanko validation runs its own event loop: keep it off the server's loop
                rec = await asyncio.to_thread(parser.parse_pdf, raw, trust_roots_from_env())
            elif q.document_text:
                rec = parser.parse_text(q.document_text)
            else:
                return _nf("hissa_intake: no document supplied (no live registry access)")
        except (binascii.Error, ValueError, OSError, RuntimeError):
            return _nf("hissa_intake: document could not be parsed")
        if _norm(rec.survey_no) != _norm(q.survey_no) or (rec.hissa_no and _norm(rec.hissa_no) != _norm(q.hissa_no)):
            return _nf("hissa_intake: document is for a different survey/hissa number")
        ver = verify_detailed(rec)
        ha = float(rec.area.hectares) if rec.area and rec.area.hectares is not None else None
        return RegistryRecord(status="found", verification=ver.status.value, area_ha=ha, land_use=None,
                              encumbrances=list(rec.other_rights), owners=list(rec.owners),
                              source="hissa_intake (offline verification: " + ",".join(ver.reasons or ["ok"]) + ")")


class BackendClient:
    """HTTP client to the backend API. Base URL: HISSA_BACKEND_URL; key: HISSA_BACKEND_KEY (operator API key)."""

    def __init__(self, base_url: Optional[str] = None, client: Optional[httpx.AsyncClient] = None,
                 api_key: Optional[str] = None):
        base = base_url or os.environ.get("HISSA_BACKEND_URL", "http://127.0.0.1:8001")
        key = api_key or os.environ.get("HISSA_BACKEND_KEY", "")
        self._http = client or httpx.AsyncClient(base_url=base, timeout=30.0,
                                                 headers={"X-API-Key": key} if key else {})

    async def _call(self, method: str, path: str, **kw: Any) -> tuple[Optional[Any], Optional[ToolError]]:
        try:
            r = await self._http.request(method, path, **kw)
        except httpx.HTTPError:
            return None, ToolError(code="backend_unreachable", message="backend API unreachable")
        if r.status_code >= 400:
            try:
                d = r.json().get("detail")
            except Exception:
                d = None
            code = d.get("code") if isinstance(d, dict) and isinstance(d.get("code"), str) else f"http_{r.status_code}"
            msg = d.get("message") if isinstance(d, dict) and isinstance(d.get("message"), str) else "request failed"
            return None, ToolError(code=code, message=msg[:500])
        return r.json(), None

    async def consent_status(self, case_id: str) -> ConsentStatusResult:
        data, err = await self._call("GET", f"/cases/{case_id}/consents")
        if err:
            return ConsentStatusResult(case_id=case_id, consents=[], error=err)
        items = [ConsentItem(person_id=str(c["person_id"]), status=c["status"], channel=c.get("channel"))
                 for c in data]
        return ConsentStatusResult(case_id=case_id, consents=items)

    async def gated_figure(self, case_id: str) -> SharesResult:
        """The backend's gated figure: the only route by which a figure reaches the agent layer."""
        data, err = await self._call("GET", f"/cases/{case_id}/gated-figure")
        if err:
            return SharesResult(case_id=case_id, available=False, unmet=[], figures=[], error=err)
        return SharesResult(
            case_id=case_id, available=bool(data["available"]),
            unmet=[GateUnmet(code=u["code"], reason=u["reason"]) for u in data["unmet"]],
            figures=[FigureOut(person_id=f["person_id"], fraction=f["fraction"], rules=f["rules"])
                     for f in data.get("figures", [])] if data["available"] else [])

    async def stall_codes(self, case_id: str) -> StallCodesResult:
        data, err = await self._call("GET", f"/cases/{case_id}/analysis")
        if err:
            return StallCodesResult(case_id=case_id, codes=[], route=None, error=err,
                                    source="hissa_case via backend")
        return StallCodesResult(case_id=case_id, route=data["route"], source="hissa_case via backend",
                                codes=[StallCodeItem(code=c["code"], resolved=False) for c in data["stall_codes"]])

    async def packet_render(self, case_id: str) -> PacketResult:
        data, err = await self._call("POST", f"/cases/{case_id}/packet")
        if err:
            return PacketResult(ok=False, error=err)
        rv, fv = data["revenue"], data["family_view"]
        return PacketResult(ok=True, kind=rv["kind"], packet_id=rv["packet_id"],
                            content_sha256=rv["manifest"]["content_sha256"],
                            pdf_sha256=rv["manifest"]["pdf_sha256"],
                            family_view_packet_id=fv["packet_id"],
                            family_view_pdf_sha256=fv["manifest"]["pdf_sha256"])

    async def transition(self, t: TransitionInput) -> TransitionResult:
        body = {"to_state": t.to_state, "idempotency_key": t.idempotency_key,
                "expected_version": t.expected_version, "payload": t.payload}
        data, err = await self._call("POST", f"/cases/{t.case_id}/transitions", json=body)
        if err:
            return TransitionResult(ok=False, case_id=t.case_id, error=err)
        return TransitionResult(ok=True, case_id=t.case_id, state=data["state"], version=data["version"])


class ValuationProvider:
    """Lazily builds the valuation model from data/raw CSVs if present, else synthetic data."""

    def __init__(self, raw_dir: Optional[Path] = None):
        self._raw = raw_dir or Path(os.environ.get("HISSA_RAW_DIR", "data/raw"))
        self._model = None
        self.source = "synthetic"

    def _build(self):
        from hissa_value import ValuationModel
        g, c = self._raw / "guidance.csv", self._raw / "comps.csv"
        if g.exists() and c.exists():
            self.source = "real"
            return ValuationModel(g, c)
        from hissa_value.synth import generate
        return ValuationModel(*generate(seed=0, n_comps=1500))

    def band(self, q: ValueBandInput) -> ValueBandResult:
        if self._model is None:
            self._model = self._build()
        v = self._model.valuate(q.state, q.taluka, q.village, q.area_ha, q.irrigated,
                                record_area_ha=q.record_area_ha, nonag_flag=q.nonag_flag,
                                title_unresolved=q.title_unresolved)
        return ValueBandResult(grade=v.grade, p10=v.p10, p50=v.p50, p90=v.p90, floor=v.floor,
                               lender_value=v.lender_value, n_comps=int(v.n_comps), pool=v.pool,
                               reasons=v.reasons, data_source=self.source)
