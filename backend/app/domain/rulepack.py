"""Rule-pack record model and validation.

Responsible for: turning raw ledger dicts into validated immutable records, classifying each as
EXECUTABLE, NEGATIVE_FINDING or UNVERIFIED, and answering date-keyed in-force questions.
Must not: read files, route, or compute shares. Raises PackError on any malformed record.
"""
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

FIELDS: tuple[str, ...] = (
    "jurisdiction", "instrument", "section_and_sub_section", "operative_quotation", "plain_paraphrase",
    "commencement_date_and_document", "effective_interval", "amendment_history", "repeal_status",
    "verification_status", "source_url", "retrieval_date", "document_identifier", "unverified_settling_document",
)
CENTRAL = "Central"
VERIFIED = "VERIFIED"
UNVERIFIED = "UNVERIFIED"
UNVERIFIED_DATE_MARK = "UNVERIFIED"
OMITTED_PREFIX = "Omitted"
SOURCE_URL_PREFIX = "https://indiacode.gov.in/"
_INTERVAL_RE = re.compile(r"^(\d{4}-\d{2}-\d{2}|UNVERIFIED) to (\d{4}-\d{2}-\d{2}|null)(?:[\s;(].*)?$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
INSTRUMENT_KEYS: tuple[tuple[str, str], ...] = (
    ("The Hindu Succession Act, 1956", "HSA"),
    ("The Hindu Adoptions and Maintenance Act, 1956", "HAMA"),
    ("The Hindu Minority and Guardianship Act, 1956", "HMGA"),
    ("The Hindu Marriage Act, 1955", "HMA"),
    ("The Muslim Personal Law (Shariat) Application Act, 1937", "MPLSAA"),
)


class PackError(ValueError):
    """The rule pack is malformed; the system must not start."""


class RecordKind(StrEnum):
    """How a record may be used. Only EXECUTABLE records may drive a rule."""

    EXECUTABLE = "EXECUTABLE"
    NEGATIVE_FINDING = "NEGATIVE_FINDING"
    UNVERIFIED = "UNVERIFIED"


class Provision(StrEnum):
    """Date-keyed state of a provision."""

    IN_FORCE = "IN_FORCE"
    NOT_YET_IN_FORCE = "NOT_YET_IN_FORCE"
    OMITTED = "OMITTED"


@dataclass(frozen=True)
class Record:
    """One validated ledger record."""

    record_id: str
    instrument_key: str
    kind: RecordKind
    jurisdiction: str
    instrument: str
    section: str
    operative_quotation: str
    plain_paraphrase: str
    commencement: str
    effective_from: date | None
    effective_to: date | None
    amendment_history: str
    omitted: bool
    source_url: str
    retrieval_date: date
    document_identifier: str
    unverified_settling_document: str | None

    def status_on(self, on: date) -> Provision:
        """Date-keyed status. Unverified records have no placeable date and are never IN_FORCE."""
        if self.effective_from is None:
            return Provision.NOT_YET_IN_FORCE
        if self.omitted:
            return Provision.OMITTED if on >= self.effective_from else Provision.IN_FORCE
        if on < self.effective_from or (self.effective_to is not None and on > self.effective_to):
            return Provision.NOT_YET_IN_FORCE
        return Provision.IN_FORCE


def _text(raw: Mapping[str, object], field: str, where: str) -> str:
    v = raw[field]
    if not isinstance(v, str) or not v.strip():
        raise PackError(f"{where}: field {field!r} must be a non-empty string")
    return v


def _date(v: str, field: str, where: str) -> date:
    if not _DATE_RE.match(v):
        raise PackError(f"{where}: field {field!r} is not an ISO date")
    try:
        return date.fromisoformat(v)
    except ValueError as e:
        raise PackError(f"{where}: field {field!r} is not a real date") from e


def _instrument_key(instrument: str, where: str) -> str:
    for prefix, key in INSTRUMENT_KEYS:
        if instrument.startswith(prefix):
            return key
    raise PackError(f"{where}: unknown instrument {instrument!r}")


def parse_record(raw: Mapping[str, object], negative_ids: frozenset[str], where: str) -> Record:
    """Validate one raw record; refuse on any malformed field or inconsistency."""
    keys = set(raw)
    if keys != set(FIELDS):
        extra, missing = sorted(keys - set(FIELDS)), sorted(set(FIELDS) - keys)
        raise PackError(f"{where}: field set mismatch, extra={extra} missing={missing}")
    jur = _text(raw, "jurisdiction", where)
    instrument = _text(raw, "instrument", where)
    section = _text(raw, "section_and_sub_section", where)
    for f in ("operative_quotation", "plain_paraphrase", "commencement_date_and_document", "effective_interval",
              "amendment_history", "repeal_status", "document_identifier"):
        _text(raw, f, where)
    status = _text(raw, "verification_status", where)
    if status not in (VERIFIED, UNVERIFIED):
        raise PackError(f"{where}: verification_status must be VERIFIED or UNVERIFIED")
    url = _text(raw, "source_url", where)
    if not url.startswith(SOURCE_URL_PREFIX):
        raise PackError(f"{where}: source_url outside {SOURCE_URL_PREFIX}")
    retrieved = _date(_text(raw, "retrieval_date", where), "retrieval_date", where)
    m = _INTERVAL_RE.match(str(raw["effective_interval"]))
    if not m:
        raise PackError(f"{where}: effective_interval unparseable")
    start_s, end_s = m.group(1), m.group(2)
    settling = raw["unverified_settling_document"]
    ikey = _instrument_key(instrument, where)
    rid = f"{jur}:{ikey}:{section}"
    if status == VERIFIED:
        if start_s == UNVERIFIED_DATE_MARK:
            raise PackError(f"{where}: VERIFIED record has an unverified interval start")
        if settling is not None:
            raise PackError(f"{where}: VERIFIED record must not carry a settling document")
        kind = RecordKind.NEGATIVE_FINDING if rid in negative_ids else RecordKind.EXECUTABLE
        start: date | None = _date(start_s, "effective_interval", where)
    else:
        if start_s != UNVERIFIED_DATE_MARK:
            raise PackError(f"{where}: UNVERIFIED record must have an UNVERIFIED interval start")
        if not isinstance(settling, str) or not settling.strip():
            raise PackError(f"{where}: UNVERIFIED record must name its settling document")
        if rid in negative_ids:
            raise PackError(f"{where}: an UNVERIFIED record cannot be a negative finding")
        kind = RecordKind.UNVERIFIED
        start = None
    end = None if end_s == "null" else _date(end_s, "effective_interval", where)
    if start is not None and end is not None and end < start:
        raise PackError(f"{where}: effective_interval ends before it starts")
    return Record(
        rid, ikey, kind, jur, instrument, section, str(raw["operative_quotation"]), str(raw["plain_paraphrase"]),
        str(raw["commencement_date_and_document"]), start, end, str(raw["amendment_history"]),
        str(raw["repeal_status"]).startswith(OMITTED_PREFIX), url, retrieved, str(raw["document_identifier"]),
        settling if isinstance(settling, str) else None,
    )


@dataclass(frozen=True)
class RulePack:
    """All validated records, indexed by id."""

    records: tuple[Record, ...]

    def __post_init__(self) -> None:
        ids = [r.record_id for r in self.records]
        if len(ids) != len(set(ids)):
            raise PackError("duplicate record ids in pack")

    def get(self, record_id: str) -> Record | None:
        """Return the record with this id, or None."""
        return next((r for r in self.records if r.record_id == record_id), None)

    def of_kind(self, kind: RecordKind) -> tuple[Record, ...]:
        """Records of one kind."""
        return tuple(r for r in self.records if r.kind is kind)

    def settling_documents(self) -> dict[str, str]:
        """record_id -> settling document for every unverified record."""
        return {r.record_id: r.unverified_settling_document for r in self.records if r.unverified_settling_document}

    def boundaries(self, jurisdictions: Iterable[str]) -> frozenset[date]:
        """Commencement/omission dates of verified records in the given jurisdictions."""
        js = set(jurisdictions)
        return frozenset(r.effective_from for r in self.records if r.effective_from and r.jurisdiction in js)


def build_pack(raws: Iterable[Mapping[str, object]], negative_ids: frozenset[str],
               expected_counts: Mapping[RecordKind, int]) -> RulePack:
    """Parse every record; refuse if kind counts differ from the manifest or a negative id is unknown."""
    records = tuple(parse_record(r, negative_ids, f"record {i}") for i, r in enumerate(raws))
    pack = RulePack(records)
    unknown = negative_ids - {r.record_id for r in records}
    if unknown:
        raise PackError(f"negative findings name no record: {sorted(unknown)}")
    for kind, n in expected_counts.items():
        got = len(pack.of_kind(kind))
        if got != n:
            raise PackError(f"expected {n} {kind} records, found {got}")
    return pack
