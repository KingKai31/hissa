"""Retention jobs. Run as the table owner (python -m app.retention); idempotent.

docs/DECISIONS.md sets no retention windows, so these defaults are ASSUMPTIONS (override by env):
  RETENTION_OUTBOX_DAYS=30        delivered outbox rows are deleted
  RETENTION_REVOKED_KEY_DAYS=90   revoked API keys are deleted
  RETENTION_CLOSED_DAYS=180       ABANDONED / ROUTED_* cases: personal data erased after last activity
  RETENTION_CERTIFIED_DAYS=730    CERTIFIED cases: personal data erased after last activity
  Consent confirmation tokens are dropped as soon as they expire.
Erasure = crypto-erasure of the field-encrypted values (ciphertext overwritten, so no key or backup of the
row's plaintext remains in the live DB) plus nulling of other personal columns. The hash-chained audit log
holds no PII by design and is never modified except for one appended 'retention_erased' event."""
import os
import sys
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from .audit import append_event
from .models import (
    ApiKey, Case, CaseAccess, Consent, Document, Event, Outbox, Person,
)
from .statemachine import State

CLOSED = (State.ABANDONED, State.ROUTED_DLSA, State.ROUTED_FREE_CAMP)
ACTOR = "system:retention"
ERASED = "[erased]"


def _days(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


def erase_case(s: Session, case: Case, now: datetime) -> None:
    s.execute(update(Person).where(Person.case_id == case.id).values(
        name_enc=ERASED, relation=None, gender=None, residence=None, death_date=None))
    s.execute(update(Document).where(Document.case_id == case.id).values(meta=None))
    s.execute(update(Consent).where(Consent.case_id == case.id).values(record=None))
    s.execute(update(CaseAccess).where(CaseAccess.case_id == case.id, CaseAccess.revoked_at.is_(None))
              .values(revoked_at=now))
    case.erased_at = now
    s.flush()
    append_event(s, case.id, "retention_erased", case.state.value, case.state.value, case.version,
                 ACTOR, {"erased_at": now.isoformat()})


def run(s: Session, now: Optional[datetime] = None) -> dict:
    now = now or datetime.now(timezone.utc)
    out = {}
    d = timedelta(days=_days("RETENTION_OUTBOX_DAYS", 30))
    out["outbox_deleted"] = s.execute(
        delete(Outbox).where(Outbox.delivered_at.is_not(None), Outbox.delivered_at < now - d)).rowcount
    d = timedelta(days=_days("RETENTION_REVOKED_KEY_DAYS", 90))
    out["api_keys_deleted"] = s.execute(
        delete(ApiKey).where(ApiKey.revoked_at.is_not(None), ApiKey.revoked_at < now - d)).rowcount

    last = select(Event.case_id, func.max(Event.created_at).label("t")).group_by(Event.case_id).subquery()
    erased = 0
    for states, name, default in ((CLOSED, "RETENTION_CLOSED_DAYS", 180),
                                  ((State.CERTIFIED,), "RETENTION_CERTIFIED_DAYS", 730)):
        cutoff = now - timedelta(days=_days(name, default))
        for case in s.execute(
            select(Case).join(last, last.c.case_id == Case.id)
            .where(Case.state.in_(states), Case.erased_at.is_(None), last.c.t < cutoff).with_for_update()
        ).scalars().all():
            erase_case(s, case, now)
            erased += 1
    out["cases_erased"] = erased

    dropped = 0
    for c in s.execute(select(Consent).where(Consent.record.is_not(None))).scalars():
        conf = (c.record or {}).get("confirmation")
        if conf and datetime.fromisoformat(conf["expires_at"]) < now:
            rec = dict(c.record)
            rec["confirmation"] = None
            c.record = rec
            dropped += 1
    s.flush()
    out["expired_tokens_dropped"] = dropped
    return out


if __name__ == "__main__":
    from .db import get_sessionmaker
    with get_sessionmaker().begin() as sess:
        print(run(sess))
    sys.exit(0)
