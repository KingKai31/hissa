"""Safety guards: no Aadhaar/OTP handling, no cold outbound calls."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# Survey numbers use groups of <=5 digits. Any digit run of 6+ (after dropping
# spaces/hyphens) is Aadhaar-shaped (12, VID 16) or OTP-shaped (6-8) and is rejected.
_RUN = re.compile(r"\d{6,}")


def is_sensitive_digits(s: str) -> bool:
    return bool(_RUN.search(re.sub(r"[\s\-]", "", s)))


class OutboundNotAllowed(Exception):
    pass


@dataclass
class CallbackRegistry:
    """Outbound calls are allowed only for an explicitly requested callback."""
    _reqs: dict[str, str] = field(default_factory=dict)  # callback_id -> phone
    _done: set[str] = field(default_factory=set)

    def request(self, callback_id: str, phone: str) -> None:
        self._reqs[callback_id] = phone

    def place(self, callback_id: str, ivr) -> None:
        if callback_id not in self._reqs or callback_id in self._done:
            raise OutboundNotAllowed(f"no pending callback request {callback_id!r}")
        self._done.add(callback_id)
        ivr.place_callback(callback_id, self._reqs[callback_id])
