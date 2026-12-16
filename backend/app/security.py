"""Operator API keys (hashed), per-operator rate limit, RLS-scoped sessions."""
import hashlib
import os
import secrets
import threading
import time
from collections import defaultdict, deque
from typing import Optional
from uuid import UUID

from fastapi import Header, HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .db import get_sessionmaker
from .models import ApiKey, Operator


def hash_key(key: str) -> str:
    # Keys are 256-bit random, so an unsalted fast hash is sufficient.
    return hashlib.sha256(key.encode()).hexdigest()


def create_operator(s: Session, name: str, phone: Optional[str] = None,
                    role: str = "operator") -> tuple[Operator, str]:
    """Returns (operator, plaintext key). The key is shown once and never stored.
    role 'lender' keys may only read lender views (value band); they own no cases."""
    op = Operator(name_enc=name, phone_enc=phone)
    s.add(op)
    s.flush()
    key = "hk_" + secrets.token_urlsafe(32)
    s.add(ApiKey(operator_id=op.id, key_hash=hash_key(key), role=role))
    s.flush()
    return op, key


def add_key(s: Session, existing: str, new: str) -> UUID:
    """A second key for the operator who holds `existing`, so both see the same cases. Idempotent."""
    op_id, role = authenticate_role(s, existing)
    row = s.execute(select(ApiKey.operator_id, ApiKey.revoked_at).where(ApiKey.key_hash == hash_key(new))).first()
    if row is None:
        s.add(ApiKey(operator_id=op_id, key_hash=hash_key(new), role=role))
        s.flush()
    elif row[0] != op_id or row[1] is not None:
        raise ValueError("that key is already on record for another operator, or was revoked")
    return op_id


def authenticate_role(s: Session, key: Optional[str]) -> tuple[UUID, str]:
    """Look up the key as table owner (api_keys is not readable by the app role)."""
    if not key:
        raise HTTPException(401, "missing api key")
    row = s.execute(
        select(ApiKey.operator_id, ApiKey.role).join(Operator, Operator.id == ApiKey.operator_id)
        .where(ApiKey.key_hash == hash_key(key), ApiKey.revoked_at.is_(None), Operator.active.is_(True))
    ).first()
    if row is None:
        raise HTTPException(401, "invalid api key")
    return row[0], row[1]


def authenticate(s: Session, key: Optional[str]) -> UUID:
    return authenticate_role(s, key)[0]


def scope_to_operator(s: Session, operator_id: UUID) -> None:
    """Drop to the RLS-bound role for the rest of this transaction."""
    s.execute(text("SET LOCAL ROLE hissa_app"))
    s.execute(text("SELECT set_config('app.operator_id', :o, true)"), {"o": str(operator_id)})


class RateLimiter:
    def __init__(self):
        self._hits: dict[UUID, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, operator_id: UUID, limit: int, window: float = 60.0) -> Optional[int]:
        """None if allowed, else seconds to wait."""
        now = time.monotonic()
        with self._lock:
            q = self._hits[operator_id]
            while q and now - q[0] >= window:
                q.popleft()
            if len(q) >= limit:
                return max(1, int(window - (now - q[0])) + 1)
            q.append(now)
            return None

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()


def rate_limit_per_min() -> int:
    return int(os.environ.get("RATE_LIMIT_PER_MIN", "120"))


def operator_session(x_api_key: Optional[str] = Header(default=None)):
    """FastAPI dependency: authenticated, rate-limited, RLS-scoped transaction."""
    with get_sessionmaker().begin() as s:
        op_id, role = authenticate_role(s, x_api_key)
        if role != "operator":
            raise HTTPException(403, "lender keys cannot use operator endpoints")
        wait = limiter.check(op_id, rate_limit_per_min())
        if wait is not None:
            raise HTTPException(429, "rate limit exceeded", headers={"Retry-After": str(wait)})
        scope_to_operator(s, op_id)
        s.info["operator_id"], s.info["role"] = op_id, role
        yield s


def card_session(x_api_key: Optional[str] = Header(default=None)):
    """Operator OR lender key. Operators are RLS-scoped to their own cases; a lender reads any case by id
    (own-session, no RLS role) and is only ever used for the lendability card."""
    with get_sessionmaker().begin() as s:
        op_id, role = authenticate_role(s, x_api_key)
        wait = limiter.check(op_id, rate_limit_per_min())
        if wait is not None:
            raise HTTPException(429, "rate limit exceeded", headers={"Retry-After": str(wait)})
        if role == "operator":
            scope_to_operator(s, op_id)
        s.info["operator_id"], s.info["role"] = op_id, role
        yield s
