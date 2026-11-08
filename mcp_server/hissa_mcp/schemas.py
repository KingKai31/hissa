"""Strict typed tool I/O. Typed JSON only; free text is bounded and is data, never instructions."""
from __future__ import annotations

from typing import Any, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

Short = Field(min_length=1, max_length=100)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ToolError(Strict):
    code: str
    message: str = Field(max_length=500)


# ---- compute_shares -------------------------------------------------------------------------
class ShareOut(Strict):
    person_id: str
    share: str  # exact fraction, e.g. "1/3"
    is_minor: bool
    rule_ids: list[str]
    explanation: str


class AssumptionOut(Strict):
    code: str
    text: str


class SharesResult(Strict):
    status: Literal["COMPUTED", "COMPUTED_WITH_ASSUMPTIONS", "UNDETERMINED"]
    shares: list[ShareOut]
    rule_ids: list[str]
    citations: dict[str, str]
    assumptions: list[AssumptionOut]
    reason_codes: list[str]
    route: Optional[str]
    explanation: str


# ---- state_rules ----------------------------------------------------------------------------
class RuleOut(Strict):
    id: str
    citation: str
    text: str
    effective_from: str
    effective_to: Optional[str]
    signed_off: bool


class StateRulesResult(Strict):
    state: Literal["MH", "KA"]
    note: str
    state_specific: list[RuleOut]
    common: list[RuleOut]


# ---- value_band -----------------------------------------------------------------------------
class ValueBandInput(Strict):
    state: Literal["MH", "KA"]
    taluka: str = Short
    village: str = Short
    area_ha: float = Field(gt=0, le=10000)
    irrigated: bool
    record_area_ha: Optional[float] = Field(default=None, gt=0, le=10000)
    nonag_flag: bool = False
    title_unresolved: bool = False


class ValueBandResult(Strict):
    grade: Literal["A", "B", "C", "ABSTAIN"]
    p10: Optional[float]
    p50: Optional[float]
    p90: Optional[float]
    floor: Optional[float]
    lender_value: Optional[float]
    n_comps: int
    pool: Literal["village", "taluka", "none"]
    reasons: list[str]
    data_source: Literal["synthetic", "real"]


# ---- registry_lookup ------------------------------------------------------------------------
class RegistryQuery(Strict):
    state: Literal["MH", "KA"]
    district: str = Short
    taluka: str = Short
    village: str = Short
    survey_no: str = Field(min_length=1, max_length=50)
    hissa_no: str = Field(min_length=1, max_length=50)
    # the land-record document to parse + verify (untrusted data): extracted text or a base64 PDF
    document_text: Optional[str] = Field(default=None, max_length=200_000)
    document_b64: Optional[str] = Field(default=None, max_length=8_000_000)


class RegistryRecord(Strict):
    status: Literal["found", "not_found"]
    verification: Optional[Literal["VERIFIED", "UNVERIFIED", "MISMATCH"]]
    area_ha: Optional[float]
    land_use: Optional[str]
    encumbrances: list[str]
    owners: list[str]
    source: str


# ---- stall_codes ----------------------------------------------------------------------------
StallCodeName = Literal[
    "migrant_heir", "daughter_not_listed", "objection_risk", "name_mismatch",
    "multi_generation", "tenure_flag", "pacs_dues_nominee",
]


class StallCodeItem(Strict):
    code: StallCodeName
    resolved: bool


class StallCodesResult(Strict):
    case_id: str
    codes: list[StallCodeItem]
    source: str
    route: Optional[str] = None
    error: Optional[ToolError] = None


# ---- backend: consent_status / case_transition ------------------------------------------------
class ConsentItem(Strict):
    person_id: str
    status: Literal["pending", "granted", "declined", "revoked", "undetermined"]
    channel: Optional[str] = None


class ConsentStatusResult(Strict):
    case_id: str
    consents: list[ConsentItem]
    error: Optional[ToolError] = None


CaseStateName = Literal[
    "DRAFT", "INTAKE", "HEIR_GRAPH", "REACH", "SAMVAD", "PACKET_READY", "HANDED_OVER",
    "NOTICE_PERIOD", "CERTIFIED", "ROUTED_FREE_CAMP", "ROUTED_DLSA", "ABANDONED",
]


class TransitionInput(Strict):
    case_id: str = Field(min_length=1, max_length=64)
    to_state: CaseStateName
    idempotency_key: str = Field(min_length=1, max_length=200)
    expected_version: int = Field(ge=0)
    payload: dict[str, Union[str, int, bool]] = Field(default_factory=dict)


class TransitionResult(Strict):
    ok: bool
    case_id: str
    state: Optional[CaseStateName] = None
    version: Optional[int] = None
    error: Optional[ToolError] = None


# ---- packet_render --------------------------------------------------------------------------
class PacketResult(Strict):
    ok: bool
    kind: Optional[str] = None
    packet_id: Optional[str] = None
    content_sha256: Optional[str] = None
    pdf_sha256: Optional[str] = None
    family_view_packet_id: Optional[str] = None
    family_view_pdf_sha256: Optional[str] = None
    error: Optional[ToolError] = None


# ---- check_proposal -------------------------------------------------------------------------
class ProposedShares(Strict):
    kind: Literal["shares"] = "shares"
    case: dict[str, Any]  # a FamilyCase (validated by the rules engine's own model)
    shares: dict[str, str]  # person_id -> exact fraction string, e.g. {"p1": "1/2"}


class ProposedFacts(Strict):
    has_parcel: bool = False
    document_count: int = Field(default=0, ge=0)
    heir_count: int = Field(default=0, ge=0)
    consent_total: int = Field(default=0, ge=0)
    heirs_resolved: int = Field(default=0, ge=0)
    has_packet: bool = False
    heirs_noticed: int = Field(default=0, ge=0)


class ProposedTransition(Strict):
    kind: Literal["transition"] = "transition"
    from_state: CaseStateName
    to_state: CaseStateName
    facts: ProposedFacts = Field(default_factory=ProposedFacts)
    payload: dict[str, Union[str, int, bool]] = Field(default_factory=dict)


class ProposalVerdict(Strict):
    verdict: Literal["accepted", "rejected"]
    reason: str
    rule_ids: list[str]
