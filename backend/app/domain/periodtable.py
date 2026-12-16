"""Rule-pack periods: validated, jurisdiction-keyed day counts for notice and appeal.

Responsible for: turning raw period entries into a PeriodTable that satisfies the PeriodSource port.
An entry is usable only when VERIFIED and tied to a verified ledger record in the pack.
Must not: read files, hold any default number, or return a value for an unverified entry.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .jurisdictions import canonical_state
from .periods import PeriodKey
from .rulepack import UNVERIFIED, VERIFIED, PackError, RecordKind, RulePack

ENTRY_FIELDS = frozenset({"jurisdiction", "key", "days", "verification_status", "source_record_id"})


@dataclass(frozen=True)
class PeriodEntry:
    """One configured period."""

    jurisdiction: str
    key: PeriodKey
    days: int
    verified: bool
    source_record_id: str | None


@dataclass(frozen=True)
class PeriodTable:
    """All entries; get() returns only verified ones."""

    entries: tuple[PeriodEntry, ...]

    def get(self, jurisdiction: str, key: PeriodKey) -> int | None:
        """Days for a verified entry in this jurisdiction, else None (never a default)."""
        state = canonical_state(jurisdiction)
        for e in self.entries:
            if e.verified and e.jurisdiction == state and e.key is key:
                return e.days
        return None


def parse_entry(raw: Mapping[str, object], pack: RulePack, where: str) -> PeriodEntry:
    """Validate one raw entry; raise PackError on anything malformed."""
    if set(raw) != ENTRY_FIELDS:
        raise PackError(f"{where}: field set mismatch")
    state = canonical_state(str(raw["jurisdiction"]))
    if state is None:
        raise PackError(f"{where}: unregistered jurisdiction")
    try:
        key = PeriodKey(str(raw["key"]))
    except ValueError as e:
        raise PackError(f"{where}: unknown period key") from e
    days = raw["days"]
    if isinstance(days, bool) or not isinstance(days, int) or days <= 0:
        raise PackError(f"{where}: days must be a positive integer")
    status = raw["verification_status"]
    source = raw["source_record_id"]
    if status == VERIFIED:
        record = pack.get(source) if isinstance(source, str) else None
        if record is None or record.kind is not RecordKind.EXECUTABLE:
            raise PackError(f"{where}: VERIFIED period must cite a verified record in the pack")
        return PeriodEntry(state, key, days, True, str(source))
    if status != UNVERIFIED:
        raise PackError(f"{where}: verification_status must be VERIFIED or UNVERIFIED")
    return PeriodEntry(state, key, days, False, source if isinstance(source, str) else None)


def build_period_table(raws: Iterable[Mapping[str, object]], pack: RulePack) -> PeriodTable:
    """Parse every entry; refuse duplicates for one (jurisdiction, key)."""
    entries = tuple(parse_entry(r, pack, f"period {i}") for i, r in enumerate(raws))
    seen = [(e.jurisdiction, e.key) for e in entries]
    if len(seen) != len(set(seen)):
        raise PackError("duplicate period entries for one jurisdiction and key")
    return PeriodTable(entries)
