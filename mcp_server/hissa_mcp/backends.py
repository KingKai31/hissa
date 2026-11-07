"""Backend interfaces. Mocks stand in until Session 7 (registry) and Session 3 (stall codes) merge."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional, Protocol

import httpx

from .schemas import (ConsentItem, ConsentStatusResult, RegistryQuery, RegistryRecord, StallCodeItem,
                      StallCodesResult, ToolError, TransitionInput, TransitionResult, ValueBandInput,
                      ValueBandResult)


class RegistryBackend(Protocol):
    async def lookup(self, q: RegistryQuery) -> RegistryRecord: ...


class StallBackend(Protocol):
    async def codes(self, case_id: str) -> StallCodesResult: ...


class MockRegistry:
    """Deterministic placeholder; replace with the Session 7 implementation."""

    async def lookup(self, q: RegistryQuery) -> RegistryRecord:
        return RegistryRecord(status="mock", area_ha=None, land_use=None, encumbrances=[],
                              source="mock: registry integration pending (Session 7)")


class MockStallCodes:
    """Placeholder; replace with the Session 3 implementation."""

    async def codes(self, case_id: str) -> StallCodesResult:
        return StallCodesResult(case_id=case_id, codes=[], source="mock: stall-code engine pending (Session 3)")


class BackendClient:
    """HTTP client to the Session 1 backend API. Base URL from env HISSA_BACKEND_URL."""

    def __init__(self, base_url: Optional[str] = None, client: Optional[httpx.AsyncClient] = None):
        base = base_url or os.environ.get("HISSA_BACKEND_URL", "http://127.0.0.1:8001")
        self._http = client or httpx.AsyncClient(base_url=base, timeout=10.0)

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
        # Backend (Session 1) exposes no consents route yet; this targets GET /cases/{id}/consents.
        data, err = await self._call("GET", f"/cases/{case_id}/consents")
        if err:
            return ConsentStatusResult(case_id=case_id, consents=[], error=err)
        items = [ConsentItem(person_id=str(c["person_id"]), status=c["status"], channel=c.get("channel"))
                 for c in data]
        return ConsentStatusResult(case_id=case_id, consents=items)

    async def transition(self, t: TransitionInput) -> TransitionResult:
        body = {"to_state": t.to_state, "idempotency_key": t.idempotency_key,
                "expected_version": t.expected_version, "actor": "mcp", "payload": t.payload}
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
