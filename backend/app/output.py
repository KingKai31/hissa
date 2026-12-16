"""Output routes: the default pack (no figure) and the gated figure.

Responsible for: assembling typed facts from case rows, running the gate, and serialising either the
default pack or, only when the gate is fully open, the computed figure.
Must not: store a figure, include one in the default pack, or skip a precondition.
"""
from __future__ import annotations

import hashlib
from datetime import date, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from hissa_case import build_graph  # noqa: E402
from hissa_packets.pdfkit import P, build_pdf, canonical_sha256, qr_payload  # noqa: E402
from hissa_packets.revenue import Packet as PdfPacket  # noqa: E402
from hissa_rules import compute  # noqa: E402
from hissa_rules.models import Status  # noqa: E402
from sqlalchemy import select

from . import assemble, paths  # noqa: F401
from .domain.clock import Clock, SystemClock
from .domain.pack import DefaultPack, MutationBanner, NegativeSearch, standing
from .domain.share_gate import GateFacts, evaluate
from .interface.pack_json import pack_to_json
from .lifecycle_wiring import lifecycle_service
from .models import Case, Document, Packet
from .security import operator_session

router = APIRouter()
FAMILY_VIEW_KIND = "family_view"
MUTATION_DOC_TYPES = frozenset({"ferfar", "mutation"})
OPERATOR_ROLE = "operator"
BAD_SEARCH_CODE = "bad_negative_search"


def get_clock() -> Clock:
    """Dependency: the time source. Tests override it."""
    return SystemClock()


OPERATOR = Depends(operator_session)
CLOCK = Depends(get_clock)


def external_gate_facts(case_id: UUID, s=OPERATOR, clock: Clock = CLOCK) -> dict:
    """Dependency: facts owned by other streams. The lifecycle supplies its two; the rest stay absent (unmet)."""
    return lifecycle_service(s, clock).gate_facts(case_id)


EXTERNAL_FACTS = Depends(external_gate_facts)


def _case(s: Any, case_id: UUID) -> Case:
    c = s.get(Case, case_id)
    if c is None:
        raise HTTPException(404, "case not found")
    return c


def _searches(docs: list[Document]) -> tuple[NegativeSearch, ...]:
    out: list[NegativeSearch] = []
    for d in docs:
        for raw in (d.meta or {}).get("negative_searches", []):
            try:
                out.append(NegativeSearch(str(raw["register"]), date.fromisoformat(raw["searched_on"])))
            except (KeyError, TypeError, ValueError):
                detail = {"code": BAD_SEARCH_CODE, "message": "a recorded search is malformed"}
                raise HTTPException(422, detail) from None
    return tuple(out)


def build_pack(s: Any, case: Case, now: datetime, packet_id: UUID | None = None) -> DefaultPack:
    """The default pack for a case, or for one issued pack (then it may be superseded). Carries no figure."""
    docs = assemble.documents(s, case.id)
    issued = list(s.execute(select(Packet).where(Packet.case_id == case.id, Packet.kind == FAMILY_VIEW_KIND)
                            .order_by(Packet.created_at)).scalars())
    latest = issued[-1] if issued else None
    chosen = latest
    if packet_id is not None:
        chosen = next((p for p in issued if p.id == packet_id), None)
        if chosen is None:
            raise HTTPException(404, "pack not found")
    newer = latest.id if latest is not None and chosen is not None and latest.id != chosen.id else None
    changed = max((d.created_at for d in docs), default=None)
    issued_at = chosen.created_at if chosen else now
    mutation = assemble.mutation_of(case.state) != "NOT_STARTED" or any(
        d.type.lower() in MUTATION_DOC_TYPES for d in docs)
    return DefaultPack(
        case_id=case.id, issued_at=issued_at,
        standing=standing(issued_at, changed if chosen else None, newer),
        mutation_banner=MutationBanner() if mutation else None,
        negative_searches=_searches(docs))


def render_family_view(pack: DefaultPack, state: str) -> PdfPacket:
    """Family view PDF built from the default pack alone."""
    body = pack_to_json(pack)
    story: list = [P("Family view", "h1"), P(f"Case {pack.case_id}")]
    story += [P(line) for line in body["evidence_card"]]
    if body["mutation_banner"]:
        mb = body["mutation_banner"]
        story += [P(mb["title"], "h2"), P(mb["body"])]
        story += [P(f"{q['source']}: \"{q['text']}\"") for q in mb["quotes"]]
    story += [P(t) for t in body["negative_searches"]]
    story += [P(body["record_check"]), P(body["note"])]
    story += [P(t) for t in body["standing_notes"]]
    sha = canonical_sha256({"kind": FAMILY_VIEW_KIND, "pack": body})
    pdf = build_pdf(story, title=f"Hissa family view {pack.case_id}", case_id=str(pack.case_id), sha=sha,
                    footer=[body["note"]])
    man = {"packet_type": FAMILY_VIEW_KIND, "state": state, "case_id": str(pack.case_id),
           "content_sha256": sha, "pdf_sha256": hashlib.sha256(pdf).hexdigest(),
           "qr_payload": qr_payload(str(pack.case_id), sha)}
    return PdfPacket(pdf=pdf, manifest=man)


@router.get("/cases/{case_id}/pack")
def get_pack(case_id: UUID, packet_id: UUID | None = None, s=OPERATOR, clock: Clock = CLOCK) -> dict:
    """The default pack: no figure at all."""
    return pack_to_json(build_pack(s, _case(s, case_id), clock.now(), packet_id))


@router.get("/cases/{case_id}/gated-figure")
def get_gated_figure(case_id: UUID, s=OPERATOR, external: dict = EXTERNAL_FACTS) -> dict:
    """The gated figure. Computed on request, never stored; absent unless every precondition holds."""
    case = _case(s, case_id)
    own: dict[str, bool | None] = {"requester_authorised": s.info.get("role") == OPERATOR_ROLE,
                                   "engine_result_computed": None}
    result = None
    try:
        ci, _ = assemble.build_case_input(s, case)
        g = build_graph(ci)
        if g.ok:
            result = compute(g.case)
            own["engine_result_computed"] = result.status == Status.COMPUTED
    except assemble.Incomplete:
        pass
    verdict = evaluate(GateFacts(**{**external, **own}))
    if not verdict.open or result is None:
        return {"available": False,
                "unmet": [{"code": u.code.value, "reason": u.reason} for u in verdict.unmet]}
    return {"available": True, "unmet": [],
            "figures": [{"person_id": f.person_id, "fraction": str(f.share), "rules": f.rule_ids}
                        for f in result.shares]}
