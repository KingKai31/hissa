"""Jurisdiction router: (state, land class, personal law, tribal status, event date) -> exactly one module.

Responsible for: gating on unknown or excluded inputs, matching exactly one route-table cell,
verifying the selected module's records are in force and conflict-free, and returning Resolved or Refused.
Must not: use priority, default to the Hindu Succession Act, accept a lay "ancestral" claim as input,
select a rule by the authority-record date, pick a side across a statutory boundary, or compute shares.
"""
from datetime import date

from app.domain.jurisdictions import SIXTH_SCHEDULE_STATES, canonical_state
from app.domain.refusals import Refusal, RefusalCode, build_refusal
from app.domain.routetable import MODULE_KA_POST_2005, SEGMENT_DATES, partition_defects, rows_matching
from app.domain.routing import (
    PROPERTY_CHARACTER_UNDETERMINED,
    LandClass,
    PersonalLaw,
    Refused,
    Resolved,
    RouteRequest,
    SixthSchedule,
    TribalStatus,
)
from app.domain.rulepack import CENTRAL, Provision, Record, RecordKind, RulePack

HSA, HAMA, HMGA, HMA = "HSA", "HAMA", "HMGA", "HMA"
_NEG_8_2 = "8(2) - negative finding: recording an inherited interest"
_KA_HSA_SECTIONS = ("1", "2(2)", "3(e)", "6 (as printed)", "6(5) and Explanation", "8", "9", "10", "11", "12", "13",
                    "14(1) and Explanation", "14(2)", "15(1)", "15(2)(a)", "15(2)(b)", "16", "18", "19", "29",
                    "Schedule, Class I", "Schedule, Class II")
MODULE_RECORDS: dict[str, tuple[tuple[str, str], ...]] = {
    MODULE_KA_POST_2005: tuple((HSA, s) for s in _KA_HSA_SECTIONS) + (
        (HAMA, "12"), (HMA, "16(1)"), (HMA, "16(2)"),
        (HMGA, "8(1)"), (HMGA, "8(2)"), (HMGA, "8(3)"), (HMGA, "8(4)"), (HMGA, "8(5)"), (HMGA, "8(6)")),
}
MODULE_NEGATIVE_FINDINGS: dict[str, tuple[tuple[str, str], ...]] = {MODULE_KA_POST_2005: ((HMGA, _NEG_8_2),)}
MODULE_DATE_KEYED: dict[str, tuple[tuple[str, str], ...]] = {MODULE_KA_POST_2005: ((HSA, "24"),)}
MODULE_PARKED: dict[str, tuple[str, ...]] = {MODULE_KA_POST_2005: ("Karnataka:HSA:6A (Karnataka amendment)",)}


class RouterStartupError(RuntimeError):
    """The route table is not a partition; the system must not start."""


class JurisdictionRouter:
    """Resolve a RouteRequest against the route table and a validated rule pack."""

    def __init__(self, pack: RulePack) -> None:
        defects = partition_defects()
        if defects:
            raise RouterStartupError(f"route table is not a partition: {defects[:3]}")
        self._pack = pack
        self._docs = pack.settling_documents()

    def _refuse(self, *codes: RefusalCode) -> Refused:
        return Refused(tuple(build_refusal(c, self._docs) for c in codes))

    def _gates(self, req: RouteRequest, state: str | None) -> list[RefusalCode]:
        out: list[RefusalCode] = []
        if state is None:
            out.append(RefusalCode.STATE_UNKNOWN)
        if req.alleged_occurred_on is None:
            out.append(RefusalCode.ALLEGED_DATE_MISSING)
        elif req.alleged_occurred_until is not None and req.alleged_occurred_until < req.alleged_occurred_on:
            out.append(RefusalCode.DATE_RANGE_INVALID)
        elif req.alleged_occurred_until is not None and self._spans_boundary(
                state, req.alleged_occurred_on, req.alleged_occurred_until):
            out.append(RefusalCode.DATE_RANGE_SPANS_BOUNDARY)
        if req.land_class is LandClass.UNKNOWN:
            out.append(RefusalCode.LAND_CLASS_UNKNOWN)
        if req.personal_law is PersonalLaw.UNKNOWN:
            out.append(RefusalCode.PERSONAL_LAW_UNKNOWN)
        if req.tribal_status is TribalStatus.UNKNOWN:
            out.append(RefusalCode.TRIBAL_STATUS_UNKNOWN)
        elif req.tribal_status is TribalStatus.SCHEDULED_TRIBE:
            out.append(RefusalCode.SCHEDULED_TRIBE_EXCLUDED)
        if req.sixth_schedule is SixthSchedule.YES:
            out.append(RefusalCode.SIXTH_SCHEDULE_BARRED)
        elif req.sixth_schedule is SixthSchedule.UNKNOWN and (state is None or state in SIXTH_SCHEDULE_STATES):
            out.append(RefusalCode.SIXTH_SCHEDULE_STATUS_UNKNOWN)
        return out

    def _spans_boundary(self, state: str | None, start: date, end: date) -> bool:
        scope = {CENTRAL} | ({state} if state else set())
        bounds = set(SEGMENT_DATES) | set(self._pack.boundaries(scope))
        return any(start < b <= end for b in bounds)

    def _active(self, state: str, on: date, ikey: str, section: str, kinds: tuple[RecordKind, ...]) -> list[Record]:
        return [r for r in self._pack.records
                if r.instrument_key == ikey and r.section == section and r.kind in kinds
                and r.jurisdiction in (CENTRAL, state) and r.status_on(on) is Provision.IN_FORCE]

    def resolve(self, req: RouteRequest) -> Resolved | Refused:
        """Return the single module for the request, or every refusal that applies."""
        state = canonical_state(req.state)
        gates = self._gates(req, state)
        if gates or state is None or req.alleged_occurred_on is None:
            return self._refuse(*gates)
        on = req.alleged_occurred_on
        rows = rows_matching(state, req.land_class, req.personal_law, on)
        if not rows:
            return self._refuse(RefusalCode.NO_ROUTE)
        if len(rows) > 1:
            return self._refuse(RefusalCode.MULTIPLE_ROUTES)
        outcome = rows[0].outcome
        if isinstance(outcome, RefusalCode):
            return self._refuse(outcome)
        return self._resolve_module(outcome, state, req, on)

    def _resolve_module(self, module: str, state: str, req: RouteRequest, on: date) -> Resolved | Refused:
        ids: list[str] = []
        for ikey, section in MODULE_RECORDS[module]:
            found = self._active(state, on, ikey, section, (RecordKind.EXECUTABLE,))
            if len(found) > 1:
                return self._refuse(RefusalCode.RULE_CONFLICT)
            if not found:
                return self._refuse(RefusalCode.MODULE_RECORD_MISSING)
            ids.append(found[0].record_id)
        negatives: list[str] = []
        for ikey, section in MODULE_NEGATIVE_FINDINGS[module]:
            found = self._active(state, on, ikey, section, (RecordKind.NEGATIVE_FINDING,))
            if len(found) != 1:
                return self._refuse(RefusalCode.MODULE_RECORD_MISSING)
            negatives.append(found[0].record_id)
        keyed: list[tuple[str, Provision]] = []
        for ikey, section in MODULE_DATE_KEYED[module]:
            recs = [r for r in self._pack.records if r.instrument_key == ikey and r.section == section
                    and r.jurisdiction == CENTRAL and r.kind is not RecordKind.UNVERIFIED]
            if len(recs) != 1:
                return self._refuse(RefusalCode.MODULE_RECORD_MISSING)
            keyed.append((recs[0].record_id, recs[0].status_on(on)))
        parked = tuple((rid, self._docs[rid]) for rid in MODULE_PARKED[module] if rid in self._docs)
        return Resolved(
            module, tuple(ids), tuple(negatives), tuple(keyed), parked, on, req.authority_record_date,
            PROPERTY_CHARACTER_UNDETERMINED, req.asserted_property_character is not None)


def refusal_codes(outcome: Resolved | Refused) -> tuple[RefusalCode, ...]:
    """Codes of a refused outcome (empty when resolved)."""
    return tuple(r.code for r in outcome.refusals) if isinstance(outcome, Refused) else ()


__all__ = ["JurisdictionRouter", "Refusal", "RouterStartupError", "refusal_codes"]
