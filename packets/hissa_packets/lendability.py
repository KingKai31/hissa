"""Lendability card: typed JSON + PDF. Case id + parcel id only; no PII. Charges are per-state, never mixed."""
from __future__ import annotations

import hashlib
from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator
from reportlab.lib.units import mm

from .pdfkit import P, build_pdf, canonical_sha256, qr_payload, table

ID = r"^[A-Za-z0-9][A-Za-z0-9-]{2,39}$"
GRADES = ("A", "B", "C", "ABSTAIN")


class Mutation(str, Enum):
    RECORDED = "RECORDED"          # 7/12 or RTC already in the heirs' names
    PENDING = "PENDING"            # application filed
    NOT_STARTED = "NOT_STARTED"    # record still in the deceased's name


class SuccessionStatus(str, Enum):
    COMPUTED = "COMPUTED"
    COMPUTED_WITH_ASSUMPTIONS = "COMPUTED_WITH_ASSUMPTIONS"
    UNDETERMINED = "UNDETERMINED"


class Borrower(str, Enum):
    FARMER = "FARMER"
    TRADER = "TRADER"
    PROCESSING_UNIT = "PROCESSING_UNIT"


class Colour(str, Enum):
    GREEN = "green"
    AMBER = "amber"
    RED = "red"


class HeirStatus(str, Enum):
    COMPLETE = "complete"
    INCOMPLETE = "incomplete"
    UNDETERMINED = "undetermined"


# state -> charge kind -> (label, statute). Never mixed: a card lists only its own state's section.
CHARGES: dict[str, dict[str, tuple[str, str]]] = {
    "MH": {"MCS_S48": ("Co-operative society charge", "MCS Act s.48"),
           "MH_AGRI_CREDIT_1974": ("State agricultural credit (banks) charge", "MH Agricultural Credit (Banks) Act 1974")},
    "KA": {"BOJA": ("Boja (loan charge) entry in the RTC", "Boja entry"),
           "KA_AGRI_CREDIT_1974": ("State agricultural credit charge", "Karnataka Agricultural Credit Operations Act 1974")},
}


class ValueIn(BaseModel):
    """Subset of hissa_value.Valuation the card needs."""
    model_config = ConfigDict(extra="forbid")
    grade: Literal["A", "B", "C", "ABSTAIN"]
    p10: Optional[float] = None

    @model_validator(mode="after")
    def _v(self):
        if self.grade != "ABSTAIN" and (self.p10 is None or self.p10 <= 0):
            raise ValueError("graded value needs positive p10")
        return self

    @classmethod
    def from_valuation(cls, v) -> "ValueIn":  # hissa_value.Valuation
        return cls(grade=v.grade, p10=v.lender_value)


class LendabilityInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: str = Field(pattern=ID)
    parcel_id: str = Field(pattern=ID)
    state: Literal["MH", "KA"]
    mutation: Mutation
    succession: SuccessionStatus
    heirs_documented: bool
    dispute: bool = False
    recorded_charges: list[str] = Field(default_factory=list)  # kinds from this state's list only
    borrower: Borrower = Borrower.FARMER
    value: ValueIn

    @model_validator(mode="after")
    def _state_charges(self):
        bad = [k for k in self.recorded_charges if k not in CHARGES[self.state]]
        if bad:
            raise ValueError(f"charge kinds {bad} do not belong to state {self.state}")
        return self


class ChargeItem(BaseModel):
    kind: str
    label: str
    statute: str
    recorded: bool


class ChargeSection(BaseModel):
    state: Literal["MH", "KA"]
    items: list[ChargeItem]


class ValueOut(BaseModel):
    grade: Literal["A", "B", "C", "ABSTAIN"]
    lender_p10: Optional[float]   # None when ABSTAIN
    text: str


class Action(BaseModel):
    action: Literal["open_case"]
    case_id: str
    reason: str


class LendabilityCard(BaseModel):
    case_id: str
    parcel_id: str
    state: Literal["MH", "KA"]
    title_status: Colour
    title_reasons: list[str]
    heir_status: HeirStatus
    charges: ChargeSection
    value: ValueOut
    route_notes: list[str]
    actions: list[Action]
    disclaimer: str = "Information for lenders; not a title opinion. Revenue officers decide."


def title_colour(i: LendabilityInput) -> tuple[Colour, list[str]]:
    red, amber = [], []
    if i.dispute:
        red.append("Dispute or litigation reported")
    if i.succession == SuccessionStatus.UNDETERMINED:
        red.append("Succession undetermined")
    if i.mutation == Mutation.NOT_STARTED:
        red.append("Record still in deceased's name; mutation not started")
    if red:
        return Colour.RED, red
    if i.mutation == Mutation.PENDING:
        amber.append("Mutation pending")
    if i.succession == SuccessionStatus.COMPUTED_WITH_ASSUMPTIONS:
        amber.append("Succession computed with assumptions")
    if not i.heirs_documented:
        amber.append("Heirs not fully documented")
    if amber:
        return Colour.AMBER, amber
    return Colour.GREEN, ["Mutation recorded, heirs documented, no dispute"]


def heir_status(i: LendabilityInput) -> HeirStatus:
    if i.succession == SuccessionStatus.UNDETERMINED:
        return HeirStatus.UNDETERMINED
    return HeirStatus.COMPLETE if i.heirs_documented else HeirStatus.INCOMPLETE


def route_notes(i: LendabilityInput) -> list[str]:
    n = []
    if i.state == "MH":
        n.append("State 1974-Act charge: create/verify the charge under the MH Agricultural Credit (Banks) Act 1974.")
        n.append("Co-op charge: for society finance, MCS Act s.48 charge applies; get the society's no-dues letter.")
    else:
        n.append("State 1974-Act charge: create/verify the charge under the Karnataka Agricultural Credit Operations Act 1974.")
        n.append("Co-op charge: for society finance, record the boja entry in the RTC; get the society's no-dues letter.")
    n.append("Crop loans are sized on the district scale of finance; the value band does not set the crop-loan limit.")
    if i.borrower in (Borrower.TRADER, Borrower.PROCESSING_UNIT):
        n.append("CGTMSE cover may be explored for this trader/processing unit.")
    return n


def build_card(i: LendabilityInput) -> LendabilityCard:
    colour, reasons = title_colour(i)
    items = [ChargeItem(kind=k, label=l, statute=s, recorded=k in i.recorded_charges)
             for k, (l, s) in CHARGES[i.state].items()]
    v = i.value
    if v.grade == "ABSTAIN":
        vo = ValueOut(grade="ABSTAIN", lender_p10=None, text="ABSTAIN — no value shown")
    else:
        vo = ValueOut(grade=v.grade, lender_p10=round(v.p10), text=f"P10 Rs {round(v.p10):,} (grade {v.grade})")
    actions = [Action(action="open_case", case_id=i.case_id, reason="; ".join(reasons))] if colour == Colour.RED else []
    return LendabilityCard(case_id=i.case_id, parcel_id=i.parcel_id, state=i.state, title_status=colour,
                           title_reasons=reasons, heir_status=heir_status(i),
                           charges=ChargeSection(state=i.state, items=items), value=vo,
                           route_notes=route_notes(i), actions=actions)


def card_pdf(card: LendabilityCard) -> tuple[bytes, dict]:
    st = [P("Lendability card", "h1"),
          table([["Case", card.case_id], ["Parcel", card.parcel_id], ["State", card.state]],
                [40 * mm, 125 * mm], header=False),
          P(f"Title status: {card.title_status.value.upper()}", "h2")]
    st += [P("• " + r) for r in card.title_reasons]
    st += [P(f"Heir status: {card.heir_status.value}", "h2"),
           P(f"Charges ({card.state})", "h2"),
           table([["Charge", "Basis", "Recorded"]] +
                 [[c.label, c.statute, "yes" if c.recorded else "no"] for c in card.charges.items],
                 [70 * mm, 70 * mm, 25 * mm]),
           P("Value band", "h2"), P(card.value.text),
           P("Lending route", "h2")] + [P("• " + r) for r in card.route_notes]
    if card.actions:
        st += [P("Action: open_case", "h2"), P(card.actions[0].reason)]
    sha = canonical_sha256({"kind": "lendability", "card": card.model_dump(mode="json")})
    pdf = build_pdf(st, title=f"Hissa lendability {card.case_id}", case_id=card.case_id, sha=sha,
                    footer=[card.disclaimer])
    return pdf, {"packet_type": "lendability", "case_id": card.case_id, "content_sha256": sha,
                 "pdf_sha256": hashlib.sha256(pdf).hexdigest(), "qr_payload": qr_payload(card.case_id, sha)}
