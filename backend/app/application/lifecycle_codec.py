"""JSON form of a case's lifecycle state.

Responsible for: turning the immutable lifecycle Case, its CaseFacts and the route facts into plain JSON and
back, rejecting anything malformed.
Must not: default a missing field, accept an unknown enum value, or touch storage.
"""
from dataclasses import dataclass
from datetime import date
from typing import Any

from app.application.case_routing import CaseRouteFacts
from app.domain.clocks import DateRange
from app.domain.lifecycle import Case, HistoryEntry
from app.domain.notice import NoticeRecord, Objection, ServiceMode
from app.domain.phases import Phase
from app.domain.routing import LandClass, PersonalLaw, SixthSchedule, TribalStatus
from app.domain.service_errors import STORED_STATE_UNREADABLE, ServiceError, ServiceErrorKind
from app.domain.suspends import AliveClaim, CaseFacts, DeathFact, Recording, SuspendKind

SCHEMA_VERSION = 1


@dataclass(frozen=True)
class Stored:
    """Everything the lifecycle needs from storage."""

    route: CaseRouteFacts | None
    case: Case
    facts: CaseFacts


def fresh() -> Stored:
    """State of a case the lifecycle has not yet been asked about."""
    return Stored(None, Case(), CaseFacts())


def _d(v: date | None) -> str | None:
    return None if v is None else v.isoformat()


def _pd(v: Any) -> date | None:
    return None if v is None else date.fromisoformat(v)


def _range(v: DateRange | None) -> dict[str, str] | None:
    return None if v is None else {"earliest": v.earliest.isoformat(), "latest": v.latest.isoformat()}


def _unrange(v: Any) -> DateRange | None:
    return None if v is None else DateRange(date.fromisoformat(v["earliest"]), date.fromisoformat(v["latest"]))


def encode(s: Stored) -> dict[str, Any]:
    """Plain-JSON form."""
    r, c, f = s.route, s.case, s.facts
    return {
        "v": SCHEMA_VERSION,
        "route": None if r is None else {
            "state": r.state, "land_class": r.land_class.value, "personal_law": r.personal_law.value,
            "tribal_status": r.tribal_status.value, "sixth_schedule": r.sixth_schedule.value,
        },
        "case": {
            "phase": c.phase.value, "open_suspends": [k.value for k in c.open_suspends],
            "pack_stale": c.pack_stale, "terminal_reason": c.terminal_reason,
            "history": [{"on": h.on.isoformat(), "kind": h.kind, "detail": h.detail} for h in c.history],
        },
        "facts": {
            "deaths": [{"person_id": d.person_id, "alleged": _range(d.alleged), "in_heir_graph": d.in_heir_graph,
                        "alive_claim": d.alive_claim.value} for d in f.deaths],
            "governing_rules": [list(x) for x in f.governing_rules],
            "heir_ids": list(f.heir_ids),
            "notices": [{"heir_id": n.heir_id, "served_on": n.served_on.isoformat(), "mode": n.mode.value}
                        for n in f.notices],
            "objections": [{"heir_id": o.heir_id, "filed_on": o.filed_on.isoformat(), "disposed_on": _d(o.disposed_on)}
                           for o in f.objections],
            "parcel_lineage_open": f.parcel_lineage_open,
            "office_return_reasons_open": list(f.office_return_reasons_open),
            "order_recorded_on": _d(f.order_recorded_on),
            "appeal_resolved": f.appeal_resolved,
            "heir_recording": [[h, st.value] for h, st in f.heir_recording],
            "alienation_intended": f.alienation_intended,
            "has_minor_heir": f.has_minor_heir,
            "court_permission_on_file": f.court_permission_on_file,
        },
    }


def decode(raw: dict[str, Any]) -> Stored:
    """Rebuild typed state; any malformed field raises ServiceError(STORED_STATE_UNREADABLE)."""
    try:
        if raw["v"] != SCHEMA_VERSION:
            raise ValueError("schema version")
        r, c, f = raw["route"], raw["case"], raw["facts"]
        route = None if r is None else CaseRouteFacts(
            str(r["state"]), LandClass(r["land_class"]), PersonalLaw(r["personal_law"]),
            TribalStatus(r["tribal_status"]), SixthSchedule(r["sixth_schedule"]),
        )
        case = Case(
            phase=Phase(c["phase"]),
            open_suspends=tuple(SuspendKind(k) for k in c["open_suspends"]),
            pack_stale=bool(c["pack_stale"]),
            history=tuple(HistoryEntry(date.fromisoformat(h["on"]), str(h["kind"]), str(h["detail"]))
                          for h in c["history"]),
            terminal_reason=c["terminal_reason"],
        )
        facts = CaseFacts(
            deaths=tuple(DeathFact(str(d["person_id"]), _unrange(d["alleged"]), bool(d["in_heir_graph"]),
                                   AliveClaim(d["alive_claim"])) for d in f["deaths"]),
            governing_rules=tuple((str(p), str(m)) for p, m in f["governing_rules"]),
            heir_ids=tuple(str(h) for h in f["heir_ids"]),
            notices=tuple(NoticeRecord(str(n["heir_id"]), date.fromisoformat(n["served_on"]), ServiceMode(n["mode"]))
                          for n in f["notices"]),
            objections=tuple(Objection(str(o["heir_id"]), date.fromisoformat(o["filed_on"]), _pd(o["disposed_on"]))
                             for o in f["objections"]),
            parcel_lineage_open=bool(f["parcel_lineage_open"]),
            office_return_reasons_open=tuple(str(x) for x in f["office_return_reasons_open"]),
            order_recorded_on=_pd(f["order_recorded_on"]),
            appeal_resolved=bool(f["appeal_resolved"]),
            heir_recording=tuple((str(h), Recording(st)) for h, st in f["heir_recording"]),
            alienation_intended=bool(f["alienation_intended"]),
            has_minor_heir=bool(f["has_minor_heir"]),
            court_permission_on_file=bool(f["court_permission_on_file"]),
        )
    except (KeyError, TypeError, ValueError) as e:
        raise ServiceError(ServiceErrorKind.INTERNAL, STORED_STATE_UNREADABLE,
                           "The saved case state could not be read.") from e
    return Stored(route, case, facts)
