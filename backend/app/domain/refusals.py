"""Refusal catalogue: every way the router declines, with code, reason and basis.

Responsible for: the closed set of named refusals, each carrying a stable code, a human-readable
reason, the provision or judgment it rests on, and (where one exists) the document that settles it.
Also the single refusal type for the whole domain: RefusalError carries a Refusal when a function must raise.
Covers router refusals, lifecycle refusals (Stream D) and share-gate preconditions (Stream F, GATE_*).
Must not: contain a generic or pending state, compute anything, or read files.
"""

from dataclasses import dataclass
from enum import StrEnum


class RefusalCode(StrEnum):
    """Stable refusal codes. Never rename a shipped code; add a new one."""

    ALLEGED_DATE_MISSING = "ALLEGED_DATE_MISSING"
    DATE_RANGE_INVALID = "DATE_RANGE_INVALID"
    DATE_RANGE_SPANS_BOUNDARY = "DATE_RANGE_SPANS_BOUNDARY"
    STATE_UNKNOWN = "STATE_UNKNOWN"
    LAND_CLASS_UNKNOWN = "LAND_CLASS_UNKNOWN"
    PERSONAL_LAW_UNKNOWN = "PERSONAL_LAW_UNKNOWN"
    PERSONAL_LAW_NOT_SUPPORTED = "PERSONAL_LAW_NOT_SUPPORTED"
    TRIBAL_STATUS_UNKNOWN = "TRIBAL_STATUS_UNKNOWN"
    SCHEDULED_TRIBE_EXCLUDED = "SCHEDULED_TRIBE_EXCLUDED"
    SIXTH_SCHEDULE_STATUS_UNKNOWN = "SIXTH_SCHEDULE_STATUS_UNKNOWN"
    SIXTH_SCHEDULE_BARRED = "SIXTH_SCHEDULE_BARRED"
    ART_371A_NAGALAND = "ART_371A_NAGALAND"
    ART_371G_MIZORAM = "ART_371G_MIZORAM"
    KERALA_JHF_ABOLISHED = "KERALA_JHF_ABOLISHED"
    KERALA_SHARIAT_UNVERIFIED = "KERALA_SHARIAT_UNVERIFIED"
    GOA_CIVIL_CODE_ROUTE = "GOA_CIVIL_CODE_ROUTE"
    UP_REVENUE_CODE_S108 = "UP_REVENUE_CODE_S108"
    HSA_S4_2_UNSETTLED_BETWEEN_HIGH_COURTS = "HSA_S4_2_UNSETTLED_BETWEEN_HIGH_COURTS"
    PRE_HSA_EVENT = "PRE_HSA_EVENT"
    KARNATAKA_S6A_UNVERIFIED = "KARNATAKA_S6A_UNVERIFIED"
    TAMIL_NADU_S29A_UNVERIFIED = "TAMIL_NADU_S29A_UNVERIFIED"
    MAHARASHTRA_1994_COMMENCEMENT_CONFLICT = "MAHARASHTRA_1994_COMMENCEMENT_CONFLICT"
    STATE_NOT_VERIFIED = "STATE_NOT_VERIFIED"
    NO_ROUTE = "NO_ROUTE"
    MULTIPLE_ROUTES = "MULTIPLE_ROUTES"
    RULE_CONFLICT = "RULE_CONFLICT"
    MODULE_RECORD_MISSING = "MODULE_RECORD_MISSING"
    CASE_SUSPENDED = "CASE_SUSPENDED"
    CASE_TERMINAL = "CASE_TERMINAL"
    INVALID_TRANSITION = "INVALID_TRANSITION"
    SINGLE_NAME_NOC_REFUSED = "SINGLE_NAME_NOC_REFUSED"
    CLOCK_NOT_STARTED = "CLOCK_NOT_STARTED"
    NO_HEIRS_TO_NOTICE = "NO_HEIRS_TO_NOTICE"
    NOT_A_PERMANENT_REFUSAL = "NOT_A_PERMANENT_REFUSAL"
    PERIOD_NOT_CONFIGURED = "PERIOD_NOT_CONFIGURED"
    PERIOD_INVALID = "PERIOD_INVALID"
    UNRECOGNISED_SERVICE_MODE = "UNRECOGNISED_SERVICE_MODE"
    GATE_JURISDICTION_RESOLVED = "GATE_JURISDICTION_RESOLVED"
    GATE_RULE_PACK_FULLY_CHECKED = "GATE_RULE_PACK_FULLY_CHECKED"
    GATE_RULE_PACK_SIGNED_OFF = "GATE_RULE_PACK_SIGNED_OFF"
    GATE_EVENT_DATE_FIXED = "GATE_EVENT_DATE_FIXED"
    GATE_NO_CONTESTED_DEPENDENCY = "GATE_NO_CONTESTED_DEPENDENCY"
    GATE_EVIDENCE_NOT_STALE = "GATE_EVIDENCE_NOT_STALE"
    GATE_PROOF_PATH_STRENGTH_MET = "GATE_PROOF_PATH_STRENGTH_MET"
    GATE_PARCEL_VERSION_UNAMBIGUOUS = "GATE_PARCEL_VERSION_UNAMBIGUOUS"
    GATE_NO_OPEN_SUSPEND_OR_REFUSAL = "GATE_NO_OPEN_SUSPEND_OR_REFUSAL"
    GATE_NOTICE_SERVED_NO_OBJECTION = "GATE_NOTICE_SERVED_NO_OBJECTION"
    GATE_CONFIRMATIONS_COMPETENT = "GATE_CONFIRMATIONS_COMPETENT"
    GATE_IDENTITY_LINKED = "GATE_IDENTITY_LINKED"
    GATE_ENGINE_RESULT_COMPUTED = "GATE_ENGINE_RESULT_COMPUTED"
    GATE_REQUESTER_AUTHORISED = "GATE_REQUESTER_AUTHORISED"


@dataclass(frozen=True)
class RefusalSpec:
    """Catalogue entry. settled_by_records names ledger records whose settling document resolves it."""

    code: RefusalCode
    reason: str
    rests_on: str
    resolving_document: str | None = None
    settled_by_records: tuple[str, ...] = ()


@dataclass(frozen=True)
class Refusal:
    """A refusal as returned to callers."""

    code: RefusalCode
    reason: str
    rests_on: str
    resolving_document: str | None
    detail: str | None = None


class RefusalError(Exception):
    """Raised where a function must stop; carries the one Refusal type."""

    def __init__(self, refusal: Refusal) -> None:
        super().__init__(f"{refusal.code}: {refusal.detail or refusal.reason}")
        self.refusal = refusal

    @property
    def code(self) -> RefusalCode:
        """The catalogue code."""
        return self.refusal.code

    @property
    def reason(self) -> str:
        """The catalogue reason."""
        return self.refusal.reason


_S = RefusalSpec
_C = RefusalCode
_GATE = "Figure gate: every precondition must hold before a figure is released (docs/OUTPUT_LAYERS.md)."
_UNSETTLED_HC = "A High Court or Supreme Court ruling settling the effect of the 2005 omission of HSA s.4(2)."

CATALOGUE: dict[RefusalCode, RefusalSpec] = {
    s.code: s
    for s in (
        _S(
            _C.ALLEGED_DATE_MISSING,
            "The alleged date of the succession event is unknown, so no rule can be selected.",
            "Rule selection is keyed to the alleged occurrence date (HSA s.6 w.e.f. 2005-09-09; s.24 omitted w.e.f. 2005-09-09).",
            "Any document stating the date of the death or event.",
        ),
        _S(
            _C.DATE_RANGE_INVALID,
            "The alleged date range ends before it starts.",
            "Router input contract.",
            "A corrected date range.",
        ),
        _S(
            _C.DATE_RANGE_SPANS_BOUNDARY,
            "The alleged date range spans a statutory commencement or omission date; the system will not pick a side.",
            "Commencement dates in the loaded rule pack (e.g. HSA s.6 and s.24, 2005-09-09).",
            "A document narrowing the event date to one side of the boundary.",
        ),
        _S(
            _C.STATE_UNKNOWN,
            "The state or union territory is not one of the registered jurisdictions.",
            "Router input contract: every Indian state and union territory has a slot.",
            "A valid state or UT.",
        ),
        _S(
            _C.LAND_CLASS_UNKNOWN,
            "Land class (agricultural or not) is unknown; it is never defaulted.",
            "HSA s.4(2) (omitted 2005) and UP Revenue Code s.108 key on agricultural land.",
            "The revenue record classifying the land.",
        ),
        _S(
            _C.PERSONAL_LAW_UNKNOWN,
            "Personal law is unknown; it is never defaulted to Hindu law.",
            "HSA s.2(1)-(2) application clause; Indian Succession Act 1925 ss.29-30.",
            "A document establishing the deceased's personal law.",
        ),
        _S(
            _C.PERSONAL_LAW_NOT_SUPPORTED,
            "No executable rule module exists for this personal law; only Hindu-law intestacy is supported.",
            "Muslim Personal Law (Shariat) Application Act 1937 s.2; Indian Succession Act 1925 ss.31-56.",
            "A checked rule pack for that personal law.",
        ),
        _S(
            _C.TRIBAL_STATUS_UNKNOWN,
            "Scheduled Tribe status is unknown. Unknown is not 'not tribal'; tribal claimants identify as Hindu on every document.",
            "Hindu Succession Act 1956 s.2(2).",
            "A Scheduled Tribe certificate or an authoritative negative determination.",
        ),
        _S(
            _C.SCHEDULED_TRIBE_EXCLUDED,
            "Members of Scheduled Tribes are excluded from the Hindu Succession Act.",
            "Hindu Succession Act 1956 s.2(2).",
            "A Central Government notification directing that the Act applies.",
        ),
        _S(
            _C.SIXTH_SCHEDULE_STATUS_UNKNOWN,
            "The land may lie in a Sixth Schedule area and its status is unknown; it is never defaulted to 'not'.",
            "Constitution of India, Sixth Schedule para 3.",
            "The revenue record locating the land outside any autonomous district.",
        ),
        _S(
            _C.SIXTH_SCHEDULE_BARRED,
            "Land in a Sixth Schedule autonomous area is governed by tribal custom and district-council law.",
            "Constitution of India, Sixth Schedule para 3.",
        ),
        _S(
            _C.ART_371A_NAGALAND,
            "Parliamentary Acts on Naga customary law and land do not apply in Nagaland unless its Assembly decides.",
            "Constitution of India, Article 371A.",
        ),
        _S(
            _C.ART_371G_MIZORAM,
            "Parliamentary Acts on Mizo customary law and land do not apply in Mizoram unless its Assembly decides.",
            "Constitution of India, Article 371G.",
        ),
        _S(
            _C.KERALA_JHF_ABOLISHED,
            "The joint Hindu family was abolished in Kerala in 1976; coparcenary logic does not apply.",
            "Joint Hindu family abolished in Kerala in 1976 (Hissa master record s.5.4; statute text not in the ledger); the commencement of the Kerala amendment to HSA s.15 is not established.",
            "The abolition statute (text not in ledger); Kerala Gazette notification commencing Kerala Act 17 of 2016, s.2.",
            settled_by_records=("Kerala:HSA:15 (Kerala amendment)",),
        ),
        _S(
            _C.KERALA_SHARIAT_UNVERIFIED,
            "The Kerala substitution of Shariat Act s.2 has no checked commencement date.",
            "Muslim Personal Law (Shariat) Application Act 1937 s.2 (Kerala substitution; Kerala Act 42 of 1963).",
            settled_by_records=("Kerala:MPLSAA:2 (Kerala substitution)",),
        ),
        _S(
            _C.GOA_CIVIL_CODE_ROUTE,
            "Goa follows the Portuguese Civil Code, not the Hindu Succession Act.",
            "Goa follows the Portuguese Civil Code route (Hissa master record s.5.4; statute text not in the ledger).",
            "A checked rule pack for the Goa Civil Code succession provisions.",
        ),
        _S(
            _C.UP_REVENUE_CODE_S108,
            "Uttar Pradesh applies its own order of succession to agricultural holdings, and whether the 2005 omission of HSA s.4(2) displaces it is unsettled between High Courts (Allahabad HC and Delhi HC differ); the system does not pick a side.",
            "Uttar Pradesh Revenue Code, s.108 (text not in the ledger); Hindu Succession Act 1956 s.4(2) (omitted 2005).",
            "A checked rule pack for UP Revenue Code s.108.",
        ),
        _S(
            _C.HSA_S4_2_UNSETTLED_BETWEEN_HIGH_COURTS,
            "The effect of the 2005 omission of HSA s.4(2) on agricultural land is unsettled between High Courts "
            "(Delhi HC and Allahabad HC differ; Babu Ram v. Santokh Singh (2019) applied s.22 in Himachal Pradesh). "
            "The system does not pick a side.",
            "Hindu Succession Act 1956 s.4(2) (omitted 2005); Babu Ram v. Santokh Singh (2019); UP Revenue Code s.108.",
            _UNSETTLED_HC,
        ),
        _S(
            _C.PRE_HSA_EVENT,
            "The event predates the Hindu Succession Act 1956; pre-Act law is not supported.",
            "Hindu Succession Act 1956, commencement 1956-06-17.",
            "A checked rule pack for pre-1956 Hindu law.",
        ),
        _S(
            _C.KARNATAKA_S6A_UNVERIFIED,
            "For events before 2005-09-09 the Karnataka s.6A amendment may govern, and its commencement date is not established.",
            "Hindu Succession Act 1956 s.6A (Karnataka amendment), Karnataka Act 23 of 1994.",
            settled_by_records=("Karnataka:HSA:6A (Karnataka amendment)",),
        ),
        _S(
            _C.TAMIL_NADU_S29A_UNVERIFIED,
            "Tamil Nadu amendment s.29-A has no established commencement date (1989 vs 1990 conflict).",
            "Hindu Succession Act 1956 s.29-A (Tamil Nadu amendment), Tamil Nadu Act 1 of 1990.",
            settled_by_records=("Tamil Nadu:HSA:29-A (Tamil Nadu amendment)",),
        ),
        _S(
            _C.MAHARASHTRA_1994_COMMENCEMENT_CONFLICT,
            "Maharashtra's 1994 amendment commencement is contested (22 June vs 26 September 1994) for pre-2005 events.",
            "Hindu Succession (Maharashtra Amendment) Act 1994.",
            "Maharashtra Gazette notification fixing the commencement of the 1994 Act.",
        ),
        _S(
            _C.STATE_NOT_VERIFIED,
            "No checked law is registered for this jurisdiction; the system does not claim coverage it lacks.",
            "Hissa architecture: checked law grows one jurisdiction at a time.",
            "A checked rule pack for the jurisdiction.",
        ),
        _S(_C.NO_ROUTE, "No rule module matches this combination.", "Router contract: zero matches refuse."),
        _S(
            _C.MULTIPLE_ROUTES,
            "More than one rule module matches this combination.",
            "Router contract: multiple matches refuse.",
        ),
        _S(
            _C.RULE_CONFLICT,
            "Two in-force records conflict inside the selected route.",
            "Router contract: intra-route conflict refuses.",
        ),
        _S(
            _C.MODULE_RECORD_MISSING,
            "A record the selected module depends on is absent, not yet checked against its source, or not in force.",
            "Rule-pack loader contract.",
        ),
        _S(
            _C.CASE_SUSPENDED,
            "The case is paused on a named condition and resumes when that condition is met.",
            "Scoped suspends with machine-checkable resume predicates (Hissa master record s.3.8).",
        ),
        _S(
            _C.CASE_TERMINAL,
            "The case has ended; a new case must be opened.",
            "Lifecycle terminal exits (master record s.3.8).",
        ),
        _S(
            _C.INVALID_TRANSITION,
            "That step is not allowed from the case's present position.",
            "Lifecycle transition rules (master record s.3.8).",
        ),
        _S(
            _C.SINGLE_NAME_NOC_REFUSED,
            "A transfer to one person only needs a registered relinquishment or a court order already in the file.",
            "Hissa master record s.6.2: single-name NOC is a refusal, never a feature.",
            "A registered relinquishment deed or a court order.",
        ),
        _S(
            _C.CLOCK_NOT_STARTED,
            "The authority has not recorded the event, so no procedural clock has started.",
            "Procedural and limitation clocks run from the authority-record date (master record s.3.2).",
            "The authority's recorded order or entry.",
        ),
        _S(
            _C.NO_HEIRS_TO_NOTICE,
            "No people are recorded to serve notice on.",
            "Notice and opportunity to object (KLRA s.129).",
        ),
        _S(
            _C.NOT_A_PERMANENT_REFUSAL,
            "This condition can change with new facts, so it pauses the case instead of ending it.",
            "Lifecycle terminal exits (master record s.3.8).",
        ),
        _S(
            _C.PERIOD_NOT_CONFIGURED,
            "No checked period is configured for this jurisdiction; the system assumes none.",
            "KLRA ss.128, 129, 133 and 136 are not in the checked ledger; no default period exists.",
            "A checked ledger record giving the period, added to the rule pack periods file.",
        ),
        _S(
            _C.PERIOD_INVALID,
            "The configured period is not a positive whole number of days.",
            "Rule-pack periods contract.",
        ),
        _S(
            _C.UNRECOGNISED_SERVICE_MODE,
            "The way the notice was served is not a recognised mode.",
            "The list of service modes is an assumption with no source yet; an unknown mode never passes.",
        ),
        _S(
            _C.GATE_JURISDICTION_RESOLVED,
            "The law for this land and event is not settled to exactly one rule set.",
            _GATE,
        ),
        _S(_C.GATE_RULE_PACK_FULLY_CHECKED, "The rule set for this place is not in the fully checked register.", _GATE),
        _S(_C.GATE_RULE_PACK_SIGNED_OFF, "The rule set has not been signed off by an advocate.", _GATE),
        _S(_C.GATE_EVENT_DATE_FIXED, "The date of the event is missing or falls across a change in the law.", _GATE),
        _S(_C.GATE_NO_CONTESTED_DEPENDENCY, "A fact this rests on is contested.", _GATE),
        _S(_C.GATE_EVIDENCE_NOT_STALE, "Evidence this rests on has changed since it was last assessed.", _GATE),
        _S(_C.GATE_PROOF_PATH_STRENGTH_MET, "A chain of evidence behind this is too weak.", _GATE),
        _S(_C.GATE_PARCEL_VERSION_UNAMBIGUOUS, "It is not settled which version of the parcel this concerns.", _GATE),
        _S(_C.GATE_NO_OPEN_SUSPEND_OR_REFUSAL, "The case is paused or refused on a named condition.", _GATE),
        _S(_C.GATE_NOTICE_SERVED_NO_OBJECTION, "Notice is not shown as served, or an objection is open.", _GATE),
        _S(
            _C.GATE_CONFIRMATIONS_COMPETENT,
            "A needed confirmation is missing, or its giver is not competent to give it.",
            _GATE,
        ),
        _S(_C.GATE_IDENTITY_LINKED, "A person is not linked to their records.", _GATE),
        _S(_C.GATE_ENGINE_RESULT_COMPUTED, "The rules cannot reach a result without assumptions.", _GATE),
        _S(_C.GATE_REQUESTER_AUTHORISED, "The requester is not authorised to ask for this figure.", _GATE),
    )
}

_MISSING = [c for c in RefusalCode if c not in CATALOGUE]
if _MISSING:
    raise RuntimeError(f"refusal catalogue incomplete: {_MISSING}")


def build_refusal(code: RefusalCode, settling_docs: dict[str, str] | None = None, detail: str | None = None) -> Refusal:
    """Materialise a catalogue entry, resolving ledger-sourced settling documents by record id."""
    spec = CATALOGUE[code]
    docs = [settling_docs[r] for r in spec.settled_by_records if settling_docs and r in settling_docs]
    resolving = " ; ".join(docs) if docs else spec.resolving_document
    return Refusal(spec.code, spec.reason, spec.rests_on, resolving, detail)


def refuse(code: RefusalCode, detail: str | None = None) -> RefusalError:
    """Build the exception to raise for a catalogue code, with optional case-specific detail."""
    return RefusalError(build_refusal(code, None, detail))
