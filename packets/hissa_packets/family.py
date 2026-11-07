"""Family view: one PDF, identical for every heir. Default legal shares from hissa_rules; UNDETERMINED -> no numbers."""
from __future__ import annotations

import hashlib

from hissa_rules import FamilyCase, compute
from hissa_rules.models import Status
from pydantic import BaseModel, ConfigDict, field_validator
from reportlab.lib.units import mm

from .pdfkit import CASE_ID, P, build_pdf, canonical_sha256, qr_payload, table
from .revenue import Packet

UNDETERMINED_LINE = "Undetermined — free legal aid (DLSA)"
FOOTER = ["Default legal position under the stated rules, for information. Not a partition deed or legal advice.",
          "Same document for every heir. Revenue officers and courts decide."]


class FamilyViewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: str
    family: FamilyCase
    labels: dict[str, str] = {}  # optional person_id -> display name

    @field_validator("case_id")
    @classmethod
    def _c(cls, v):
        if not CASE_ID.match(v):
            raise ValueError("bad case_id")
        return v


def build_family_view(inp: FamilyViewInput) -> Packet:
    res = compute(inp.family)
    lab = lambda pid: inp.labels.get(pid, pid)  # noqa: E731
    st: list = [P("Family view — default legal shares", "h1"), P(f"Case {inp.case_id}")]
    if res.status == Status.UNDETERMINED:
        st += [P(UNDETERMINED_LINE, "h1"),
               P("The rules engine cannot determine shares for this family. Reasons: " +
                 ", ".join(res.reason_codes).replace("_", " ").lower() + ".")]
        man_extra = {"status": res.status.value, "reason_codes": res.reason_codes}
    else:
        rows = [["Heir", "Default share", "Rule(s)", "Why"]]
        for s in res.shares:
            rows.append([lab(s.person_id), str(s.share), ", ".join(s.rule_ids), s.explanation])
        st += [P(f"Status: {res.status.value.replace('_', ' ').lower()}"),
               table(rows, [32 * mm, 22 * mm, 35 * mm, 76 * mm]),
               P("Rules applied", "h2"),
               table([["Rule", "Citation"]] + [[k, v] for k, v in sorted(res.citations.items())],
                     [45 * mm, 120 * mm]),
               P("Inputs used", "h2"),
               table([["Input", "Value"]] + [[k, str(v)] for k, v in res.inputs_used.items()], [50 * mm, 115 * mm])]
        if res.assumptions:
            st += [P("Assumptions", "h2")] + [P(f"{a.code}: {a.text}") for a in res.assumptions]
        man_extra = {"status": res.status.value, "rule_ids": res.rule_ids}
    sha = canonical_sha256({"kind": "family_view", "case": inp.case_id, "status": res.status.value,
                            "shares": [(s.person_id, str(s.share)) for s in res.shares],
                            "reasons": res.reason_codes})
    pdf = build_pdf(st, title=f"Hissa family view {inp.case_id}", case_id=inp.case_id, sha=sha, footer=FOOTER)
    man = {"packet_type": "family_view", "state": inp.family.state.value, "case_id": inp.case_id,
           "content_sha256": sha, "pdf_sha256": hashlib.sha256(pdf).hexdigest(),
           "qr_payload": qr_payload(inp.case_id, sha), **man_extra}
    return Packet(pdf=pdf, manifest=man)
