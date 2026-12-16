"""Wire shape and fixed wording for a case's documents and defects.

Responsible for: mapping stored upload metadata and computed stall codes to the two read responses.
Must not: accept a proposed value, check a signature itself, or contain any banned word.
"""
from typing import Any

SIGNATURE_VALID = "valid"
SIGNATURE_INVALID = "invalid"
SIGNATURE_UNVERIFIED = "unverified"
SIGNATURE_NOT_PRESENT = "not_present"
BASIS_REPORTED = "reported_at_upload"
BASIS_NONE = "nothing_recorded"

# stored record field -> wire name; anything else in the metadata is not returned
PROPOSAL_FIELDS = {
    "owners": "recorded_names",
    "listed_heirs": "listed_relative_names",
    "mutations": "mutation_entries",
    "property_type": "property_type",
    "property_source": "property_source",
    "tenure_restricted": "tenure_restricted",
    "tenure_note": "tenure_note",
    "pacs_dues": "pacs_dues",
    "pacs_nominee": "pacs_nominee",
    "objection_filed": "objection_filed",
    "dispute": "dispute",
    "will_exists": "will_exists",
    "prior_release": "prior_release",
    "prior_partition": "prior_partition",
}

DEFECT_REASONS = {
    "migrant_heir": "A living family member lives away from the village.",
    "daughter_not_listed": "A daughter is not on the family list or the land record.",
    "objection_risk": "The record shows something that may lead to an objection.",
    "name_mismatch": "A name is written differently in two places.",
    "multi_generation": "More than one death in the family affects this record.",
    "tenure_flag": "The record shows a restriction on this land.",
    "pacs_dues_nominee": "The record shows cooperative society dues or a society nominee.",
}

NOT_ASSESSED_CODE = "CASE_DETAILS_INCOMPLETE"
NOT_ASSESSED_DEFAULT = "The case details are not complete enough to check."
NOT_ASSESSED_REASONS = {
    "no_parcel": "The case has no land parcel yet.",
    "deceased_missing": "The case needs exactly one person recorded as deceased.",
    "deceased_profile_incomplete": "The deceased person needs a gender and a date of death.",
    "heir_gender_unknown": "The gender of a family member cannot be told from the stated relation.",
}


def signature(meta: dict[str, Any] | None) -> tuple[str, str]:
    """(state, basis). The server holds no file, so this only restates what the upload reported."""
    sig = (meta or {}).get("signature")
    if not isinstance(sig, dict) or not isinstance(sig.get("present"), bool):
        return SIGNATURE_UNVERIFIED, BASIS_NONE
    if not sig["present"]:
        return SIGNATURE_NOT_PRESENT, BASIS_REPORTED
    if sig.get("error"):
        return SIGNATURE_UNVERIFIED, BASIS_REPORTED
    if not (sig.get("intact") is True and sig.get("valid") is True):
        return SIGNATURE_INVALID, BASIS_REPORTED
    return (SIGNATURE_VALID if sig.get("trusted") is True else SIGNATURE_UNVERIFIED), BASIS_REPORTED


def proposals(meta: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Every read value on the document. No acceptance step exists, so each is marked not accepted."""
    record = (meta or {}).get("record")
    if not isinstance(record, dict):
        return []
    return [{"field": wire, "proposed_value": record[key], "accepted": False}
            for key, wire in PROPOSAL_FIELDS.items()
            if record.get(key) not in (None, "", [], {})]
