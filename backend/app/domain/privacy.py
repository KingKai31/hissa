"""Personal-data classification vocabulary.

Responsible for: the closed set of classes every stored column is assigned to.
Must not: decide handling at runtime; handling rules live in ARCHITECTURE.md.
"""
from enum import StrEnum


class DataClass(StrEnum):
    """Sensitivity class of a stored column."""

    NONE = "none"  # no personal data
    PERSONAL = "personal"  # relates to an identifiable person
    IDENTIFYING = "identifying"  # directly identifies a claimant; encrypted or hashed at rest
    SENSITIVE = "sensitive"  # protected attribute (gender, minority, family relations, consent)
