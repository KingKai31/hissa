"""Pure rules for women-heir protections and consent tokens. No DB, no I/O."""
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta
from typing import Optional

SAFE_CHANNELS = frozenset({"sakhi", "in_person"})
COOL_OFF = timedelta(days=30)
RELEASE_CHOICES = frozenset({"release", "sale"})
CHOICES = frozenset({"keep_share", "release", "sale"})
DEFAULT_CHOICE = "keep_share"
PRIMARY_PURPOSE = "succession_processing"
PURPOSES = frozenset({PRIMARY_PURPOSE, "data_sharing_with_authority", "voice_contact"})
TOKEN_TTL = timedelta(hours=24)

FEMALE_RELATIONS = frozenset({
    "daughter", "wife", "widow", "mother", "sister", "granddaughter", "daughter_in_law",
    "widowed_daughter_in_law", "grandmother", "aunt", "niece",
})
MALE_RELATIONS = frozenset({
    "son", "husband", "father", "brother", "grandson", "grandfather", "uncle", "nephew",
})


def is_female(gender: Optional[str], relation: Optional[str]) -> bool:
    if gender:
        return gender.upper() in ("F", "FEMALE")
    return (relation or "").strip().lower() in FEMALE_RELATIONS


def needs_protection(gender: Optional[str], relation: Optional[str]) -> bool:
    """Female, or gender unknown and relation not clearly male (fail safe)."""
    if gender:
        return gender.upper() in ("F", "FEMALE")
    return (relation or "").strip().lower() not in MALE_RELATIONS


def channel_ok(protected: bool, channel: str, via_initiator: bool) -> bool:
    return not protected or (channel in SAFE_CHANNELS and not via_initiator)


def new_token() -> tuple[str, str]:
    """(plaintext, sha256). 192-bit random; only the hash is stored."""
    t = secrets.token_urlsafe(24)
    return t, hash_token(t)


def hash_token(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


_PIN = re.compile(r"^\d{3,10}$")


def is_spoken_pin(t: str) -> bool:
    """Short or numeric codes are PINs, which are never accepted as confirmation."""
    return bool(_PIN.match(t)) or len(t) < 20


def token_matches(presented: str, stored_hash: str) -> bool:
    return hmac.compare_digest(hash_token(presented), stored_hash)


def cool_off_end(start: datetime) -> datetime:
    return start + COOL_OFF
