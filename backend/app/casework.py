"""Writes for persons, relations, documents, notices, consents. Every write holds the case
row lock and appends an audit event (no PII in event payloads). Caller owns the transaction."""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .audit import append_event
from .models import (
    Case, Channel, Consent, ConsentStatus, Document, Notice, Person, PersonRole, Relation, RelationKind,
)
from .protections import (
    DEFAULT_CHOICE, PRIMARY_PURPOSE, RELEASE_CHOICES, TOKEN_TTL, channel_ok, cool_off_end,
    is_spoken_pin, needs_protection, new_token, token_matches,
)
from .services import CaseNotFound


class Refusal(Exception):
    def __init__(self, code: str, message: str = "", status: int = 422):
        super().__init__(message or code)
        self.code, self.status = code, status


def _now() -> datetime:  # patched in tests
    return datetime.now(timezone.utc)


def lock_case(s: Session, case_id: UUID) -> Case:
    case = s.execute(select(Case).where(Case.id == case_id).with_for_update()).scalar_one_or_none()
    if case is None:
        raise CaseNotFound()
    return case


def audit(s: Session, case: Case, type_: str, actor: str, payload: dict) -> None:
    append_event(s, case.id, type_, case.state.value, case.state.value, case.version, actor, payload)


def _person(s: Session, case: Case, person_id: UUID) -> Person:
    p = s.get(Person, person_id)
    if p is None or p.case_id != case.id:
        raise Refusal("person_not_found", status=404)
    return p


# ---- persons / relations / documents -------------------------------------------------

def add_person(s, case, actor, name: str, relation: str, role: PersonRole) -> Person:
    """Initiator supplies name + relation only (DPDP data minimisation)."""
    p = Person(case_id=case.id, role=role, name_enc=name, relation=relation)
    s.add(p)
    s.flush()
    audit(s, case, "person_added", actor, {"person_id": str(p.id), "role": role.value})
    return p


def update_person(s, case, actor, person_id: UUID, changes: dict) -> Person:
    p = _person(s, case, person_id)
    for k, v in changes.items():
        setattr(p, "name_enc" if k == "name" else k, v)
    s.flush()
    audit(s, case, "person_updated", actor, {"person_id": str(p.id), "fields": sorted(changes)})
    return p


def set_profile(s, case, actor, person_id: UUID, changes: dict) -> Person:
    """The heir's own flow fills the rest. Living heirs only after their notice is acknowledged."""
    p = _person(s, case, person_id)
    if p.role == PersonRole.heir and not _acknowledged(s, p.id):
        raise Refusal("notice_not_acknowledged", "a family member must acknowledge notice before profile data")
    for k, v in changes.items():
        setattr(p, k, v)
    s.flush()
    audit(s, case, "person_profile_set", actor, {"person_id": str(p.id), "fields": sorted(changes)})
    return p


def add_relation(s, case, actor, from_id: UUID, to_id: UUID, kind: RelationKind) -> Relation:
    if from_id == to_id:
        raise Refusal("invalid_relation", "a person cannot relate to themself")
    _person(s, case, from_id)
    _person(s, case, to_id)
    r = Relation(case_id=case.id, from_person_id=from_id, to_person_id=to_id, kind=kind)
    try:
        with s.begin_nested():
            s.add(r)
            s.flush()
    except IntegrityError:
        raise Refusal("relation_exists", status=409)
    audit(s, case, "relation_added", actor, {"relation_id": str(r.id), "kind": kind.value})
    return r


def add_document(s, case, actor, type_: str, sha256: str, source: str, meta: Optional[dict]) -> Document:
    d = Document(case_id=case.id, type=type_, sha256=sha256.lower(), source=source, meta=meta)
    s.add(d)
    s.flush()
    audit(s, case, "document_added", actor, {"document_id": str(d.id), "type": type_, "sha256": d.sha256})
    return d


# ---- notices ---------------------------------------------------------------------------

def _acknowledged(s: Session, person_id: UUID) -> bool:
    return s.execute(
        select(Notice.id).where(Notice.person_id == person_id, Notice.acknowledged_at.is_not(None)).limit(1)
    ).first() is not None


def send_notice(s, case, actor, person_id: UUID, channel: str, via_initiator: bool) -> Notice:
    p = _person(s, case, person_id)
    if p.role != PersonRole.heir:
        raise Refusal("not_an_heir")
    if not channel_ok(needs_protection(p.gender, p.relation), channel, via_initiator):
        raise Refusal("protected_channel",
                      "notice to a woman family member must go via sakhi or in_person, never via the initiator")
    n = Notice(case_id=case.id, person_id=p.id, channel=channel, via_initiator=via_initiator, sent_at=_now())
    s.add(n)
    s.flush()
    audit(s, case, "notice_sent", actor, {"notice_id": str(n.id), "person_id": str(p.id), "channel": channel})
    return n


def acknowledge_notice(s, case, actor, notice_id: UUID, via: str, via_initiator: bool) -> Notice:
    n = s.get(Notice, notice_id)
    if n is None or n.case_id != case.id:
        raise Refusal("notice_not_found", status=404)
    p = s.get(Person, n.person_id)
    if not channel_ok(needs_protection(p.gender, p.relation), via, via_initiator):
        raise Refusal("protected_channel", "a woman family member's acknowledgement cannot come via the initiator")
    if n.acknowledged_at is None:
        n.acknowledged_at = _now()
        s.flush()
        audit(s, case, "notice_acknowledged", actor, {"notice_id": str(n.id), "person_id": str(p.id)})
    return n


# ---- consents --------------------------------------------------------------------------

def _iso(d: Optional[datetime]) -> Optional[str]:
    return d.isoformat() if d else None


def _token_expiry(cool_off: Optional[str]) -> datetime:
    """Token is valid for 24h, counted from the end of any cool-off."""
    start = _now()
    if cool_off:
        start = max(start, datetime.fromisoformat(cool_off))
    return start + TOKEN_TTL


def recompute_flags(s: Session, case: Case) -> None:
    """fee_eligible/dlsa_flag/cool_off_until from consent rows. dlsa_flag and cool_off are sticky."""
    rows = s.execute(
        select(Consent, Person).join(Person, Person.id == Consent.person_id).where(Consent.case_id == case.id)
    ).all()
    fee, dlsa, cool = True, case.dlsa_flag, case.cool_off_until
    for c, p in rows:
        rec = c.record or {}
        if rec.get("guardian_conflict"):
            dlsa = True
        if needs_protection(p.gender, p.relation) and rec.get("choice") in RELEASE_CHOICES:
            dlsa = True
            if rec.get("cool_off_until"):
                t = datetime.fromisoformat(rec["cool_off_until"])
                cool = t if cool is None or t > cool else cool
            if c.status == ConsentStatus.granted:
                fee = False
    case.fee_eligible, case.dlsa_flag, case.cool_off_until = fee, dlsa, cool
    s.flush()


def create_consent(
    s, case, actor, person_id: UUID, purpose: str, decision: str, channel: Optional[str],
    choice: str, safe_word: bool, guardian_person_id: Optional[UUID], via_initiator: bool,
) -> tuple[Consent, Optional[str]]:
    """Returns (consent, confirmation_token). A 'granted' decision stays pending until confirmed
    with the one-time token; it is never confirmed by a spoken PIN."""
    p = _person(s, case, person_id)
    if p.role != PersonRole.heir or not p.listed:
        raise Refusal("not_an_heir")
    protected = needs_protection(p.gender, p.relation)
    if safe_word or decision == "declined":  # refusal always wins and resets to keep_share
        decision, choice, guardian_person_id = "declined", DEFAULT_CHOICE, guardian_person_id
    conflict = False
    if decision == "granted":
        if channel is None or not channel_ok(protected, channel, via_initiator):
            raise Refusal("protected_channel",
                          "consent from a woman family member must be taken via sakhi or in_person, never via the initiator")
        if not _acknowledged(s, p.id):
            raise Refusal("notice_not_acknowledged")
    if guardian_person_id is not None or (p.is_minor and decision == "granted"):
        if guardian_person_id is None:
            raise Refusal("guardian_required", "a minor's consent needs a guardian")
        g = _person(s, case, guardian_person_id)
        if g.id == p.id or g.is_minor or not g.alive:
            raise Refusal("invalid_guardian")
        conflict = g.role == PersonRole.heir and g.listed  # guardian gains from the case
    existing = s.execute(
        select(Consent).where(Consent.person_id == p.id, Consent.purpose == purpose)
    ).scalar_one_or_none()
    prior = (existing.record or {}) if existing else {}
    cool = prior.get("cool_off_until")
    if protected and choice in RELEASE_CHOICES and not cool:
        cool = _iso(cool_off_end(_now()))
    token, thash = (new_token() if decision == "granted" else (None, None))
    record = {
        "choice": choice, "safe_word": bool(safe_word), "guardian_conflict": conflict,
        "cool_off_until": cool, "via_initiator": via_initiator,
        "confirmation": {"hash": thash, "expires_at": _iso(_token_expiry(cool))} if token else None,
    }
    status = ConsentStatus.pending if decision == "granted" else ConsentStatus(decision)
    if existing is None:
        existing = Consent(case_id=case.id, person_id=p.id, purpose=purpose)
        s.add(existing)
    existing.status, existing.record = status, record
    existing.channel = Channel(channel) if channel else None
    existing.guardian_person_id, existing.revoked_at = guardian_person_id, None
    s.flush()
    recompute_flags(s, case)
    # safe-word use is intentionally not written to the audit payload
    audit(s, case, "consent_recorded", actor,
          {"consent_id": str(existing.id), "person_id": str(p.id), "purpose": purpose, "status": status.value})
    return existing, token


def _consent(s, case, consent_id: UUID) -> Consent:
    c = s.get(Consent, consent_id)
    if c is None or c.case_id != case.id:
        raise Refusal("consent_not_found", status=404)
    return c


def confirm_consent(s, case, actor, consent_id: UUID, token: str) -> Consent:
    c = _consent(s, case, consent_id)
    conf = (c.record or {}).get("confirmation")
    if c.status != ConsentStatus.pending or not conf:
        raise Refusal("not_awaiting_confirmation")
    if is_spoken_pin(token):
        raise Refusal("pin_not_accepted", "a spoken/numeric PIN is never accepted; use the confirmation token")
    if _now() > datetime.fromisoformat(conf["expires_at"]):
        raise Refusal("token_expired")
    if not token_matches(token, conf["hash"]):
        raise Refusal("invalid_token", status=403)
    rec = dict(c.record)
    cool = rec.get("cool_off_until")
    if cool and _now() < datetime.fromisoformat(cool):
        raise Refusal("cool_off_active", f"30-day cool-off runs until {cool}")
    rec["confirmation"] = None
    c.record, c.status = rec, ConsentStatus.granted
    s.flush()
    recompute_flags(s, case)
    audit(s, case, "consent_granted", actor, {"consent_id": str(c.id), "person_id": str(c.person_id)})
    return c


def revoke_consent(s, case, actor, consent_id: UUID) -> Consent:
    c = _consent(s, case, consent_id)
    if not c.revocable:
        raise Refusal("not_revocable")
    if c.status == ConsentStatus.revoked:
        return c
    rec = dict(c.record or {})
    rec["confirmation"] = None
    c.record, c.status, c.revoked_at = rec, ConsentStatus.revoked, _now()
    s.flush()
    recompute_flags(s, case)
    audit(s, case, "consent_revoked", actor, {"consent_id": str(c.id), "person_id": str(c.person_id)})
    return c


def list_consents(s: Session, case_id: UUID) -> list[Consent]:
    return list(s.execute(select(Consent).where(Consent.case_id == case_id).order_by(Consent.created_at)).scalars())


def women_retention(s: Session) -> dict:
    """Aggregate over the caller's cases (RLS-scoped). Retained per case is capped at its baseline."""
    cases = s.execute(select(Case).where(Case.women_baseline.is_not(None))).scalars().all()

    def agg(attr: str) -> dict:
        rows = [c for c in cases if getattr(c, attr) is not None]
        base = sum(c.women_baseline for c in rows)
        kept = sum(min(getattr(c, attr), c.women_baseline) for c in rows)
        return {"cases": len(rows), "women_at_baseline": base, "women_retained": kept,
                "share": (kept / base) if base else None}

    return {"at_packet": agg("women_at_packet"), "at_certification": agg("women_at_certification")}
