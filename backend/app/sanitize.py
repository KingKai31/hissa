"""Reject Aadhaar numbers and OTP-like values anywhere in a request body (keys and values)."""
import re
from typing import Any

from fastapi import HTTPException, Request

BAD_KEY = re.compile(r"aadhaar|aadhar|adhar|uidai|(?<![a-z])(uid|otp|pin)(?![a-z])|one[\s_-]?time", re.I)
_TWELVE = re.compile(r"(?<![A-Za-z0-9])([2-9]\d{3})[\s-]?(\d{4})[\s-]?(\d{4})(?![A-Za-z0-9])")
# identifiers the API itself issues/accepts (UUIDs, sha256 hex) can contain digit runs by chance (~0.03%/UUID)
_SAFE_ID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}|[0-9a-fA-F]{64}")
_OTP_VALUE = re.compile(r"(otp|one[\s_-]?time[\s_-]?(pass)?(code|word)?|verification code)\D{0,20}\d{4,8}", re.I)

_D = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5], [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
      [3, 4, 0, 1, 2, 8, 9, 5, 6, 7], [4, 0, 1, 2, 3, 9, 5, 6, 7, 8], [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
      [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3], [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
      [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]]
_P = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4], [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
      [8, 9, 1, 6, 0, 4, 3, 5, 2, 7], [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
      [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8]]


def verhoeff_ok(num: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(num)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def bad_string(v: str) -> bool:
    v = _SAFE_ID.sub(" ", v)  # strip UUIDs / sha256 hex embedded in e.g. idempotency keys
    for m in _TWELVE.finditer(v):
        if verhoeff_ok("".join(m.groups())):
            return True
    return bool(_OTP_VALUE.search(v))


def contains_sensitive(o: Any) -> bool:
    if isinstance(o, dict):
        return any((isinstance(k, str) and BAD_KEY.search(k)) or contains_sensitive(v) for k, v in o.items())
    if isinstance(o, (list, tuple)):
        return any(contains_sensitive(v) for v in o)
    if isinstance(o, str):
        return bad_string(o)
    if isinstance(o, int) and not isinstance(o, bool):
        s = str(o)
        return len(s) == 12 and s[0] in "23456789" and verhoeff_ok(s)
    return False


async def reject_sensitive_body(request: Request) -> None:
    """App-wide dependency. The voice webhook is excluded: signed provider payloads, no free-form user data."""
    if request.url.path.startswith("/voice") or request.method not in ("POST", "PUT", "PATCH"):
        return
    raw = await request.body()
    if not raw:
        return
    try:
        body = await request.json()
    except ValueError:
        return
    if contains_sensitive(body):
        raise HTTPException(422, {"code": "sensitive_data_rejected",
                                  "message": "Aadhaar numbers and OTPs are never accepted"})
