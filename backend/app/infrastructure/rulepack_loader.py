"""Rule-pack file loader.

Responsible for: reading the JSONL ledger and its manifest from a base directory, enforcing a size cap,
and delegating validation to the domain. Must not: edit the ledger, or start with a malformed pack.
"""

import json
from pathlib import Path

from app.domain.periodtable import PeriodTable, build_period_table
from app.domain.rulepack import PackError, RecordKind, RulePack, build_pack
from app.infrastructure.safe_paths import resolve_within

LEDGER_NAME = "tier_a_records.jsonl"
MANIFEST_NAME = "pack_manifest.json"
PERIODS_NAME = "periods.json"
MAX_PACK_BYTES = 4 * 1024 * 1024


def _read(base: Path, name: str) -> str:
    path = resolve_within(base, name)
    if not path.is_file() or path.stat().st_size > MAX_PACK_BYTES:
        raise PackError(f"{name}: missing or over {MAX_PACK_BYTES} bytes")
    return path.read_text(encoding="utf-8")


def load_pack(base: Path) -> RulePack:
    """Load and validate the pack under base; raise PackError on anything malformed."""
    try:
        manifest = json.loads(_read(base, MANIFEST_NAME))
        negatives = frozenset(manifest["negative_finding_ids"])
        counts = {RecordKind(k): int(v) for k, v in manifest["expected_counts"].items()}
        lines = [ln for ln in _read(base, LEDGER_NAME).splitlines() if ln.strip()]
        raws = [json.loads(ln) for ln in lines]
    except (json.JSONDecodeError, KeyError, ValueError, TypeError) as e:
        raise PackError(f"pack unreadable: {type(e).__name__}") from e
    if not all(isinstance(r, dict) for r in raws):
        raise PackError("every ledger line must be a JSON object")
    return build_pack(raws, negatives, counts)


def load_periods(base: Path, pack: RulePack) -> PeriodTable:
    """Load and validate periods.json under base; a missing or malformed file is a PackError."""
    try:
        raw = json.loads(_read(base, PERIODS_NAME))
        entries = raw["periods"]
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        raise PackError(f"periods unreadable: {type(e).__name__}") from e
    if not isinstance(entries, list) or not all(isinstance(r, dict) for r in entries):
        raise PackError("periods must be a list of objects")
    return build_period_table(entries, pack)
