"""Routes that wire the sibling packages: analysis, packets, lendability, voice."""
from __future__ import annotations

import base64
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from . import assemble, paths  # noqa: F401
from . import valuation
from .access import has_access
from .audit import append_event
from .models import Case, Packet
from .security import card_session, operator_session

from hissa_case import Route, build_graph, triage  # noqa: E402
from hissa_packets import (  # noqa: E402
    FamilyViewInput, KAPacketInput, LendabilityInput, MHPacketInput, build_card, build_family_view,
    build_ka_packet, build_mh_packet,
)
from hissa_packets.revenue import Deceased as MHDeceased, Doc as MHDoc, Heir as MHHeir, TreeNode  # noqa: E402

router = APIRouter()
KEEP = ("packet_type", "state", "content_sha256", "pdf_sha256")


class AnalysisOut(BaseModel):
    graph_ok: bool
    issues: list[dict]
    stall_codes: list[dict]
    route: str
    rules_status: Optional[str]
    reasons: list[str]
    family_case: Optional[dict] = None  # rules-engine FamilyCase (ids/genders/dates only; no names)


class PacketPart(BaseModel):
    packet_id: UUID
    kind: str
    manifest: dict
    pdf_b64: str


class PacketOut(BaseModel):
    revenue: PacketPart
    family_view: PacketPart


def _case(s, case_id: UUID) -> Case:
    c = s.get(Case, case_id)
    if c is None:
        raise HTTPException(404, "case not found")
    return c


def _inputs(s, case):
    try:
        return assemble.build_case_input(s, case)
    except assemble.Incomplete as e:
        raise HTTPException(422, {"code": e.code, "message": e.message})


@router.get("/cases/{case_id}/analysis", response_model=AnalysisOut)
def get_analysis(case_id: UUID, s=Depends(operator_session)):
    ci, _ = _inputs(s, _case(s, case_id))
    g = build_graph(ci)
    t = triage(ci, graph=g)
    return AnalysisOut(
        graph_ok=g.ok, issues=[i.model_dump(mode="json") for i in g.issues],
        stall_codes=[c.model_dump(mode="json") for c in t.codes], route=t.route.value,
        rules_status=t.rules_status, reasons=t.reasons,
        family_case=g.case.model_dump(mode="json") if g.ok else None)


def _store(s, case, kind: str, pk) -> PacketPart:
    row = Packet(case_id=case.id, kind=kind, status="draft", content_sha256=pk.manifest["content_sha256"],
                 meta={k: pk.manifest[k] for k in KEEP if k in pk.manifest})
    s.add(row)
    s.flush()
    return PacketPart(packet_id=row.id, kind=kind, manifest=pk.manifest,
                      pdf_b64=base64.b64encode(pk.pdf).decode())


@router.post("/cases/{case_id}/packet", response_model=PacketOut, status_code=201)
def post_packet(case_id: UUID, s=Depends(operator_session)):
    case = _case(s, case_id)
    ci, heirs = _inputs(s, case)
    g = build_graph(ci)
    if not g.ok:
        raise HTTPException(422, {"code": "graph_issues", "message": "; ".join(i.message for i in g.issues)})
    t = triage(ci, graph=g)
    if t.route == Route.DLSA:
        raise HTTPException(422, {"code": "routed_dlsa", "message": "; ".join(t.reasons)})
    p = case.parcel
    cid, parcel_id = str(case.id), f"{p.survey_no}-{p.hissa_no}".replace("/", "-")
    docs = assemble.documents(s, case.id)
    people = {m.id: m for m in ci.family.members}
    if p.state == "MH":
        inp = MHPacketInput(
            case_id=cid, parcel_id=parcel_id,
            deceased=MHDeceased(name=ci.family.deceased.name, date_of_death=ci.family.deceased.death_date,
                                village=p.village, taluka=p.taluka, district=p.district),
            heirs=[MHHeir(name=h.name_enc, relation=h.relation or "heir") for h in heirs.values() if h.alive],
            documents=[MHDoc(title=f"{d.type} extract", sha256=d.sha256) for d in docs])
        rev, kind = build_mh_packet(inp), "e-Hakk (MH)"
    else:
        nodes = [TreeNode(id="D", name=ci.family.deceased.name, relation="deceased", alive=False)]
        for m in ci.family.members:
            anchor = m.spouse_of if m.relation == "spouse" else m.parent
            nodes.append(TreeNode(id=m.id, name=m.name, relation=m.relation, parent_id=anchor or "D",
                                  alive=m.alive))
        rev = build_ka_packet(KAPacketInput(case_id=cid, parcel_id=parcel_id, village=p.village,
                                            taluka=p.taluka, district=p.district,
                                            deceased_name=ci.family.deceased.name, tree=nodes))
        kind = "Pauti Khate (KA)"
    fam = build_family_view(FamilyViewInput(case_id=cid, family=g.case,
                                            labels={k: v.name for k, v in people.items()}))
    out = PacketOut(revenue=_store(s, case, kind, rev), family_view=_store(s, case, "family_view", fam))
    append_event(s, case.id, "packet_built", case.state.value, case.state.value, case.version,
                 f"operator:{s.info['operator_id']}",
                 {"packet_ids": [str(out.revenue.packet_id), str(out.family_view.packet_id)],
                  "content_sha256": rev.manifest["content_sha256"]})
    return out


@router.get("/cases/{case_id}/lendability")
def get_lendability(case_id: UUID, s=Depends(card_session)):
    """Lender keys get the value band (P10 + grade); operator keys get the card with no value fields."""
    lender = s.info["role"] == "lender"
    if lender and not has_access(s, case_id, s.info["operator_id"]):
        raise HTTPException(404, "case not found")  # same answer as a missing case: no existence oracle
    case = _case(s, case_id)
    p = case.parcel
    ci, heirs = _inputs(s, case)
    g = build_graph(ci)
    succession = "UNDETERMINED"
    if g.ok:
        from hissa_rules import compute
        succession = compute(g.case).status.value
    rec = ci.record
    docs = assemble.documents(s, case.id)
    meta = next((d.meta for d in reversed(docs) if d.meta and "area_ha" in d.meta), {}) or {}
    v, src = (valuation.band(p.state, p.taluka, p.village, meta.get("area_ha"), bool(meta.get("irrigated")))
              if lender else (None, None))  # operators: valuation is never even computed
    value = ({"grade": "ABSTAIN"} if v is None
             else {"grade": v.grade, "p10": v.lender_value})
    inp = LendabilityInput(
        case_id=str(case.id), parcel_id=f"{p.survey_no}-{p.hissa_no}".replace("/", "-"), state=p.state,
        mutation=assemble.mutation_of(case.state), succession=succession,
        heirs_documented=assemble.heirs_documented(s, case, heirs),
        dispute=bool(rec.dispute), value=value)
    card = build_card(inp).model_dump(mode="json")
    if not lender:
        del card["value"]
        return card
    card["value_data_source"] = src
    return card
