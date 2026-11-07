"""Deterministic, explainable stall-code classifier + routing. Every code carries a rule id and evidence."""
from datetime import date
from enum import Enum
from typing import Optional

from hissa_rules import compute
from pydantic import BaseModel, ConfigDict

from .graph import CHILD, GraphResult, Issue, build_graph
from .models import DECEASED_ID, CaseInput
from .names import best, match

RULES = {
    "migrant_heir": "STALL-MIGRANT-01",
    "daughter_not_listed": "STALL-DAUGHTER-01",
    "objection_risk": "STALL-OBJECTION-01",
    "name_mismatch": "STALL-NAME-01",
    "multi_generation": "STALL-MULTIGEN-01",
    "tenure_flag": "STALL-TENURE-01",
    "pacs_dues_nominee": "STALL-PACS-01",
}
CODES = list(RULES)
OBJECTION_KINDS = {"objection", "caveat", "litigation"}


class Route(str, Enum):
    FREE_CAMP = "FREE_CAMP"
    HISSA_CASE = "HISSA_CASE"
    DLSA = "DLSA"


class StallCode(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str
    rule_id: str
    evidence: list[str]


class Triage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    route: Route
    codes: list[StallCode]
    issues: list[Issue]
    rules_status: Optional[str] = None
    reasons: list[str]

    @property
    def code_names(self) -> list[str]:
        return [c.code for c in self.codes]


def _record_names(ci: CaseInput) -> list[str]:
    r = ci.record
    out = list(r.owners)
    for m in r.mutations:
        out += [n for n in (m.from_name, m.to_name) if n]
    return out


def _descends_from_owner(ci: CaseInput, mid: str) -> bool:
    by = {m.id: m for m in ci.family.members}
    seen, cur = set(), by[mid]
    while cur.relation in CHILD and cur.id not in seen:
        seen.add(cur.id)
        p = cur.parent or DECEASED_ID
        if p == DECEASED_ID:
            return True
        if p not in by:
            return False
        cur = by[p]
    return False


def classify(ci: CaseInput) -> list[StallCode]:
    rec, fam = ci.record, ci.family
    dec, ms = fam.deceased, fam.members
    out: dict[str, list[str]] = {}

    ev = [f"{m.name} ({m.id}) lives away" + (f" in {m.residence}" if m.residence else "")
          for m in ms if m.migrated and m.alive]
    if ev:
        out["migrant_heir"] = ev

    pool = _record_names(ci) + rec.listed_heirs
    ev = []
    for m in ms:
        if m.relation == "daughter":
            nm, who = best(m.name, pool)
            if not nm.likely:
                ev.append(f"daughter {m.name} ({m.id}) not in heir list or record")
    if ev:
        out["daughter_not_listed"] = ev

    ev = []
    if rec.objection_filed:
        ev.append("objection filed")
    if rec.dispute:
        ev.append("dispute flagged")
    if rec.will_exists:
        ev.append("will exists")
    if rec.prior_release:
        ev.append("prior release deed")
    ev += [f"mutation entry '{e.kind}'" + (f": {e.note}" if e.note else "")
           for e in rec.mutations if e.kind in OBJECTION_KINDS]
    if ev:
        out["objection_risk"] = ev

    ev = []
    names = _record_names(ci)
    if rec.owners:
        nm, who = best(dec.name, names)
        if not nm.likely:
            ev.append(f"owner '{dec.name}' not found among record names")
        elif not nm.same:
            ev.append(f"owner '{dec.name}' vs record '{who}' ({nm.score:.2f})")
    for m in ms:
        nm, who = best(m.name, rec.listed_heirs)
        if nm.kind == "fuzzy":
            ev.append(f"heir '{m.name}' vs listed '{who}' ({nm.score:.2f})")
    if ev:
        out["name_mismatch"] = ev

    ev = []
    for m in ms:
        if m.alive:
            continue
        if m.death_date and m.death_date >= dec.death_date:
            ev.append(f"{m.name} ({m.id}) died after the owner; share passes on")
        elif m.relation in CHILD and _descends_from_owner(ci, m.id):
            kin = [k.name for k in ms if (k.parent == m.id and k.relation in CHILD)
                   or (k.relation == "spouse" and k.spouse_of == m.id)]
            if kin:
                ev.append(f"{m.name} ({m.id}) predeceased; share passes to {', '.join(kin)}")
    if rec.owners and not best(dec.name, rec.owners)[0].likely:
        for o in rec.owners:
            for m in (m for m in ms if not m.alive):
                if match(o, m.name).same:
                    ev.append(f"record still in name of earlier deceased {m.name} ({m.id})")
    if ev:
        out["multi_generation"] = ev

    if rec.tenure_restricted:
        out["tenure_flag"] = ["tenure-restricted land" + (f": {rec.tenure_note}" if rec.tenure_note else "")]

    ev = []
    if rec.pacs_dues:
        ev.append("PACS dues outstanding")
    if rec.pacs_nominee:
        ev.append(f"PACS nominee: {rec.pacs_nominee}")
    if ev:
        out["pacs_dues_nominee"] = ev

    return [StallCode(code=c, rule_id=RULES[c], evidence=out[c]) for c in CODES if c in out]


def triage(ci: CaseInput, as_of: Optional[date] = None, graph: Optional[GraphResult] = None) -> Triage:
    g = graph or build_graph(ci, as_of)
    codes = classify(ci)
    status, reasons = None, []
    res = compute(g.case) if g.case else None
    if res:
        status = res.status.value
    if ci.record.dispute:
        route, reasons = Route.DLSA, ["dispute flagged"]
    elif g.issues:
        route, reasons = Route.HISSA_CASE, [f"graph issue {i.code.value}" for i in g.issues]
    elif res and res.status.value == "UNDETERMINED":
        route, reasons = Route.DLSA, [f"rules engine UNDETERMINED: {', '.join(res.reason_codes)}"]
    elif codes:
        route, reasons = Route.HISSA_CASE, [f"stall code {c.code} ({c.rule_id})" for c in codes]
    elif status != "COMPUTED":
        route, reasons = Route.HISSA_CASE, [f"rules status {status}: assumptions need review"]
    else:
        route, reasons = Route.FREE_CAMP, ["simple case: no stall codes, shares computed"]
    return Triage(route=route, codes=codes, issues=g.issues, rules_status=status, reasons=reasons)
