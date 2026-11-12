"""Outbox dispatcher: delivers outbox rows to LYZR_WEBHOOK_URL (X-Webhook-Secret header).

At-least-once with an idempotency key (`Idempotency-Key: outbox-<id>`, also `id` in the body) so the
receiver can drop duplicates. Failures retry with exponential backoff, up to MAX_ATTEMPTS, then the row
is left (attempts == MAX_ATTEMPTS) for inspection. Disabled when LYZR_WEBHOOK_URL is empty.
Run: `python -m app.outbox`."""
from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx
from sqlalchemy import or_, select

from .db import get_sessionmaker
from .models import Outbox

log = logging.getLogger("hissa_outbox")
MAX_ATTEMPTS = 8


def backoff(attempts: int) -> timedelta:
    """Delay after the Nth failed attempt: 5s, 10s, 20s ... capped at 1h."""
    return timedelta(seconds=min(3600, 5 * 2 ** max(0, attempts - 1)))


def deliver_batch(url: str, secret: str, *, client: Optional[httpx.Client] = None, limit: int = 50,
                  now: Optional[datetime] = None) -> dict:
    """One pass over due rows (oldest first). Returns counts."""
    own = client is None
    client = client or httpx.Client(timeout=10)
    out = {"delivered": 0, "failed": 0}
    try:
        with get_sessionmaker().begin() as s:
            now = now or datetime.now(timezone.utc)
            rows = s.execute(
                select(Outbox).where(
                    Outbox.delivered_at.is_(None), Outbox.attempts < MAX_ATTEMPTS,
                    or_(Outbox.next_attempt_at.is_(None), Outbox.next_attempt_at <= now))
                .order_by(Outbox.id).limit(limit).with_for_update(skip_locked=True)).scalars().all()
            for r in rows:
                body = {"id": r.id, "topic": r.topic, "payload": r.payload,
                        "created_at": r.created_at.isoformat() if r.created_at else None}
                try:
                    resp = client.post(url, json=body, headers={
                        "X-Webhook-Secret": secret, "Idempotency-Key": f"outbox-{r.id}"})
                    ok = resp.is_success
                    err = None if ok else f"http {resp.status_code}"
                except httpx.HTTPError as e:
                    ok, err = False, type(e).__name__
                r.attempts += 1
                if ok:
                    r.delivered_at, r.next_attempt_at, r.last_error = now, None, None
                    out["delivered"] += 1
                else:
                    r.next_attempt_at, r.last_error = now + backoff(r.attempts), err
                    out["failed"] += 1
    finally:
        if own:
            client.close()
    return out


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    url = os.environ.get("LYZR_WEBHOOK_URL", "").strip()
    if not url:
        log.info("LYZR_WEBHOOK_URL is empty; outbox dispatcher disabled")
        return
    secret = os.environ.get("LYZR_WEBHOOK_SECRET", "")
    if not secret:
        raise SystemExit("LYZR_WEBHOOK_SECRET is required when LYZR_WEBHOOK_URL is set")
    interval = float(os.environ.get("OUTBOX_INTERVAL_SECONDS", "2"))
    log.info("outbox dispatcher started")
    while True:
        try:
            r = deliver_batch(url, secret)
            if r["delivered"] or r["failed"]:
                log.info("outbox: %s", r)
        except Exception:  # keep the worker alive; rows stay pending
            log.exception("outbox pass failed")
        time.sleep(interval)


if __name__ == "__main__":
    main()
