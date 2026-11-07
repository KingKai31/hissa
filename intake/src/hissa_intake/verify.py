from __future__ import annotations

import json
import re
from typing import Protocol

from pydantic import BaseModel, Field

from .models import LandRecord, VerifyStatus

COMPARE = ("survey_no", "hissa_no", "village", "district", "taluka", "verification_no")


class VerifyResult(BaseModel):
    status: VerifyStatus
    reasons: list[str] = Field(default_factory=list)


class OnlineVerifier(Protocol):
    def check(self, record: LandRecord) -> VerifyStatus: ...


class NullOnlineVerifier:
    """Stub: no live govt calls. A real adapter plugs in here."""

    def check(self, record: LandRecord) -> VerifyStatus:
        return VerifyStatus.UNVERIFIED


def parse_qr(payload: str) -> dict[str, str]:
    """QR payload is untrusted data: JSON object or key=value pairs separated by | ; or newlines."""
    try:
        d = json.loads(payload)
        if isinstance(d, dict):
            return {str(k).lower(): str(v) for k, v in d.items()}
    except ValueError:
        pass
    out = {}
    for part in re.split(r"[|;\n]", payload):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip().lower()] = v.strip()
    return out


def _n(v: str) -> str:
    return re.sub(r"[\s./-]+", "", v).lower()


def verify_detailed(record: LandRecord, mode: str = "offline", online: OnlineVerifier | None = None) -> VerifyResult:
    reasons: list[str] = []
    sig = record.signature
    if sig.present and not (sig.intact and sig.valid):
        return VerifyResult(status=VerifyStatus.MISMATCH, reasons=["signature_integrity_failed"])

    compared = 0
    if record.qr_payload:
        qr = parse_qr(record.qr_payload)
        for k in COMPARE:
            printed, embedded = getattr(record, k), qr.get(k)
            if printed is None or embedded is None:
                continue
            compared += 1
            if _n(printed) != _n(embedded):
                reasons.append(f"qr_mismatch:{k}")
        if reasons:
            return VerifyResult(status=VerifyStatus.MISMATCH, reasons=reasons)
        if compared < 2:
            reasons.append("qr_too_few_comparable_fields")
    else:
        reasons.append("no_qr")

    if not sig.present:
        reasons.append("no_signature")
    elif not sig.trusted:
        reasons.append("signature_untrusted")
    status = VerifyStatus.VERIFIED if not reasons else VerifyStatus.UNVERIFIED

    if mode == "online":
        on = (online or NullOnlineVerifier()).check(record)
        if on == VerifyStatus.MISMATCH:
            return VerifyResult(status=on, reasons=reasons + ["online_mismatch"])
        if on == VerifyStatus.VERIFIED:
            return VerifyResult(status=on, reasons=[])
        reasons.append("online_unverified")
    return VerifyResult(status=status, reasons=reasons)


def verify(record: LandRecord, mode: str = "offline", online: OnlineVerifier | None = None) -> VerifyStatus:
    return verify_detailed(record, mode, online).status
