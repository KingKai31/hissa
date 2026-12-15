"""Refusal catalogue: every way the router declines, with code, reason and basis.

Responsible for: the closed set of named refusals, each carrying a stable code, a human-readable
reason, the provision or judgment it rests on, and (where one exists) the document that settles it.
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


_S = RefusalSpec
_C = RefusalCode
_UNSETTLED_HC = "A High Court or Supreme Court ruling settling the effect of the 2005 omission of HSA s.4(2)."

CATALOGUE: dict[RefusalCode, RefusalSpec] = {s.code: s for s in (
    _S(_C.ALLEGED_DATE_MISSING, "The alleged date of the succession event is unknown, so no rule can be selected.",
       "Rule selection is keyed to the alleged occurrence date (HSA s.6 w.e.f. 2005-09-09; s.24 omitted w.e.f. 2005-09-09).",
       "Any document stating the date of the death or event."),
    _S(_C.DATE_RANGE_INVALID, "The alleged date range ends before it starts.",
       "Router input contract.", "A corrected date range."),
    _S(_C.DATE_RANGE_SPANS_BOUNDARY,
       "The alleged date range spans a statutory commencement or omission date; the system will not pick a side.",
       "Commencement dates in the loaded rule pack (e.g. HSA s.6 and s.24, 2005-09-09).",
       "A document narrowing the event date to one side of the boundary."),
    _S(_C.STATE_UNKNOWN, "The state or union territory is not one of the registered jurisdictions.",
       "Router input contract: every Indian state and union territory has a slot.", "A valid state or UT."),
    _S(_C.LAND_CLASS_UNKNOWN, "Land class (agricultural or not) is unknown; it is never defaulted.",
       "HSA s.4(2) (omitted 2005) and UP Revenue Code s.108 key on agricultural land.",
       "The revenue record classifying the land."),
    _S(_C.PERSONAL_LAW_UNKNOWN, "Personal law is unknown; it is never defaulted to Hindu law.",
       "HSA s.2(1)-(2) application clause; Indian Succession Act 1925 ss.29-30.",
       "A document establishing the deceased's personal law."),
    _S(_C.PERSONAL_LAW_NOT_SUPPORTED,
       "No executable rule module exists for this personal law; only Hindu-law intestacy is supported.",
       "Muslim Personal Law (Shariat) Application Act 1937 s.2; Indian Succession Act 1925 ss.31-56.",
       "A verified rule pack for that personal law."),
    _S(_C.TRIBAL_STATUS_UNKNOWN,
       "Scheduled Tribe status is unknown. Unknown is not 'not tribal'; tribal claimants identify as Hindu on every document.",
       "Hindu Succession Act 1956 s.2(2).", "A Scheduled Tribe certificate or an authoritative negative determination."),
    _S(_C.SCHEDULED_TRIBE_EXCLUDED, "Members of Scheduled Tribes are excluded from the Hindu Succession Act.",
       "Hindu Succession Act 1956 s.2(2).", "A Central Government notification directing that the Act applies."),
    _S(_C.SIXTH_SCHEDULE_STATUS_UNKNOWN,
       "The land may lie in a Sixth Schedule area and its status is unknown; it is never defaulted to 'not'.",
       "Constitution of India, Sixth Schedule para 3.", "The revenue record locating the land outside any autonomous district."),
    _S(_C.SIXTH_SCHEDULE_BARRED, "Land in a Sixth Schedule autonomous area is governed by tribal custom and district-council law.",
       "Constitution of India, Sixth Schedule para 3."),
    _S(_C.ART_371A_NAGALAND, "Parliamentary Acts on Naga customary law and land do not apply in Nagaland unless its Assembly decides.",
       "Constitution of India, Article 371A."),
    _S(_C.ART_371G_MIZORAM, "Parliamentary Acts on Mizo customary law and land do not apply in Mizoram unless its Assembly decides.",
       "Constitution of India, Article 371G."),
    _S(_C.KERALA_JHF_ABOLISHED, "The joint Hindu family was abolished in Kerala in 1976; coparcenary logic does not apply.",
       "Joint Hindu family abolished in Kerala in 1976 (Hissa master record s.5.4; statute text not in the ledger); Kerala amendment to HSA s.15 is unverified.",
       "The abolition statute (text not in ledger); Kerala Gazette notification commencing Kerala Act 17 of 2016, s.2.",
       settled_by_records=("Kerala:HSA:15 (Kerala amendment)",)),
    _S(_C.KERALA_SHARIAT_UNVERIFIED, "The Kerala substitution of Shariat Act s.2 has no verified commencement date.",
       "Muslim Personal Law (Shariat) Application Act 1937 s.2 (Kerala substitution; Kerala Act 42 of 1963).",
       settled_by_records=("Kerala:MPLSAA:2 (Kerala substitution)",)),
    _S(_C.GOA_CIVIL_CODE_ROUTE, "Goa follows the Portuguese Civil Code, not the Hindu Succession Act.",
       "Goa follows the Portuguese Civil Code route (Hissa master record s.5.4; statute text not in the ledger).",
       "A verified rule pack for the Goa Civil Code succession provisions."),
    _S(_C.UP_REVENUE_CODE_S108, "Uttar Pradesh applies its own order of heirs to agricultural holdings, and whether the 2005 omission of HSA s.4(2) displaces it is unsettled between High Courts (Allahabad HC and Delhi HC differ); the system does not pick a side.",
       "Uttar Pradesh Revenue Code, s.108 (text not in the ledger); Hindu Succession Act 1956 s.4(2) (omitted 2005).", "A verified rule pack for UP Revenue Code s.108."),
    _S(_C.HSA_S4_2_UNSETTLED_BETWEEN_HIGH_COURTS,
       "The effect of the 2005 omission of HSA s.4(2) on agricultural land is unsettled between High Courts "
       "(Delhi HC and Allahabad HC differ; Babu Ram v. Santokh Singh (2019) applied s.22 in Himachal Pradesh). "
       "The system does not pick a side.",
       "Hindu Succession Act 1956 s.4(2) (omitted 2005); Babu Ram v. Santokh Singh (2019); UP Revenue Code s.108.",
       _UNSETTLED_HC),
    _S(_C.PRE_HSA_EVENT, "The event predates the Hindu Succession Act 1956; pre-Act law is not supported.",
       "Hindu Succession Act 1956, commencement 1956-06-17.", "A verified rule pack for pre-1956 Hindu law."),
    _S(_C.KARNATAKA_S6A_UNVERIFIED,
       "For events before 2005-09-09 the Karnataka s.6A amendment may govern and its commencement is unverified.",
       "Hindu Succession Act 1956 s.6A (Karnataka amendment), Karnataka Act 23 of 1994.",
       settled_by_records=("Karnataka:HSA:6A (Karnataka amendment)",)),
    _S(_C.TAMIL_NADU_S29A_UNVERIFIED, "Tamil Nadu amendment s.29-A has an unverified commencement (1989 vs 1990 conflict).",
       "Hindu Succession Act 1956 s.29-A (Tamil Nadu amendment), Tamil Nadu Act 1 of 1990.",
       settled_by_records=("Tamil Nadu:HSA:29-A (Tamil Nadu amendment)",)),
    _S(_C.MAHARASHTRA_1994_COMMENCEMENT_CONFLICT,
       "Maharashtra's 1994 amendment commencement is contested (22 June vs 26 September 1994) for pre-2005 events.",
       "Hindu Succession (Maharashtra Amendment) Act 1994.",
       "Maharashtra Gazette notification fixing the commencement of the 1994 Act."),
    _S(_C.STATE_NOT_VERIFIED, "No verified law is registered for this jurisdiction; the system does not claim coverage it lacks.",
       "Hissa architecture: verified law grows one jurisdiction at a time.",
       "A verified rule pack for the jurisdiction."),
    _S(_C.NO_ROUTE, "No rule module matches this combination.", "Router contract: zero matches refuse."),
    _S(_C.MULTIPLE_ROUTES, "More than one rule module matches this combination.", "Router contract: multiple matches refuse."),
    _S(_C.RULE_CONFLICT, "Two in-force records conflict inside the selected route.", "Router contract: intra-route conflict refuses."),
    _S(_C.MODULE_RECORD_MISSING, "A record the selected module depends on is absent, unverified or not in force.",
       "Rule-pack loader contract."),
)}

_MISSING = [c for c in RefusalCode if c not in CATALOGUE]
if _MISSING:
    raise RuntimeError(f"refusal catalogue incomplete: {_MISSING}")


def build_refusal(code: RefusalCode, settling_docs: dict[str, str] | None = None) -> Refusal:
    """Materialise a catalogue entry, resolving ledger-sourced settling documents by record id."""
    spec = CATALOGUE[code]
    docs = [settling_docs[r] for r in spec.settled_by_records if settling_docs and r in settling_docs]
    resolving = " ; ".join(docs) if docs else spec.resolving_document
    return Refusal(spec.code, spec.reason, spec.rests_on, resolving)
