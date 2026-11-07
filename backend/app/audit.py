import hashlib
import json
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Event, Outbox

GENESIS = "0" * 64


def _ts(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def compute_hash(prev_hash: str, e: Event) -> str:
    body = json.dumps(
        {
            "case_id": str(e.case_id), "seq": e.seq, "type": e.type,
            "from_state": e.from_state, "to_state": e.to_state, "version": e.version,
            "actor": e.actor, "payload": e.payload, "idempotency_key": e.idempotency_key,
            "created_at": _ts(e.created_at),
        },
        sort_keys=True, separators=(",", ":"), ensure_ascii=True,
    )
    return hashlib.sha256((prev_hash + body).encode()).hexdigest()


def append_event(
    s: Session, case_id: UUID, type_: str, from_state: Optional[str], to_state: str,
    version: int, actor: str, payload: dict, idempotency_key: Optional[str] = None,
) -> Event:
    """Append an audit event and its outbox row. Caller must hold the case row lock
    and own the transaction, so event + outbox + state change commit atomically."""
    last = s.execute(
        select(Event).where(Event.case_id == case_id).order_by(Event.seq.desc()).limit(1)
    ).scalar_one_or_none()
    e = Event(
        case_id=case_id, seq=(last.seq + 1) if last else 1, type=type_,
        from_state=from_state, to_state=to_state, version=version, actor=actor,
        payload=payload, idempotency_key=idempotency_key,
        created_at=datetime.now(timezone.utc),
        prev_hash=last.hash if last else GENESIS, hash="",
    )
    e.hash = compute_hash(e.prev_hash, e)
    s.add(e)
    s.flush()
    s.add(Outbox(
        event_id=e.id, topic=f"case.{type_}",
        payload={"case_id": str(case_id), "seq": e.seq, "from_state": from_state,
                 "to_state": to_state, "version": version, "event_hash": e.hash},
    ))
    s.flush()
    return e


def verify_chain(s: Session, case_id: UUID) -> Optional[int]:
    """Return seq of first bad event, or None if the chain is intact."""
    prev, expect_seq = GENESIS, 1
    for e in s.execute(select(Event).where(Event.case_id == case_id).order_by(Event.seq)).scalars():
        if e.seq != expect_seq or e.prev_hash != prev or e.hash != compute_hash(prev, e):
            return e.seq
        prev, expect_seq = e.hash, expect_seq + 1
    return None
