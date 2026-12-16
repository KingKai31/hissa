"""Serialisation of the default pack to a JSON-ready dict.

Responsible for: the one wire shape of the default pack.
Must not: add any key that carries a portion of land; the shape is built from DefaultPack only.
"""
from typing import Any

from app.domain.pack import DefaultPack


def pack_to_json(pack: DefaultPack) -> dict[str, Any]:
    """Plain-JSON form of the default pack."""
    card = pack.evidence_card
    banner = pack.mutation_banner
    return {
        "case_id": str(pack.case_id),
        "issued_at": pack.issued_at.isoformat(),
        "evidence_card": [card.document_exists, card.office_recorded, card.legal_truth_not_settled],
        "mutation_banner": None if banner is None else {
            "title": banner.title,
            "body": banner.body,
            "quotes": [{"source": src, "text": text} for src, text in banner.quotes],
        },
        "negative_searches": [n.statement() for n in pack.negative_searches],
        "record_check": pack.record_check_name,
        "stale": pack.standing.stale,
        "superseded_by": None if pack.standing.superseded_by is None else str(pack.standing.superseded_by),
        "standing_notes": list(pack.standing.notes),
        "note": pack.note,
    }
