"""Family-facing wording catalogue for the output layers.

Responsible for: every fixed string that leaves the system in a pack, as a named constant, and the
negative-search sentence builder.
Must not: contain any banned word (see ci/banned_words.py), any share figure, or any old evidence label.
"""
from datetime import date

CARD_DOCUMENT_EXISTS = "A document exists"
CARD_OFFICE_RECORDED = "An office recorded an entry"
CARD_LEGAL_TRUTH_NOT_SETTLED = "The entry does not settle who holds the right"

MUTATION_BANNER_TITLE = "About a mutation entry"
MUTATION_BANNER_BODY = (
    "A mutation entry records that an office noted a change. It is kept "
    "for revenue purposes and does not decide who holds the right."
)
QUOTE_BHIMABAI = "does not create or extinguish the title over such land"
CITE_BHIMABAI = "Bhimabai Mahadeo Kambekar"
QUOTE_KARAM_SINGH = "mutation entries do not confer title"
CITE_KARAM_SINGH = "Karam Singh v. Amarjit Singh, 2025 INSC 1238"

RECORD_CHECK_NAME = "Post-mutation record check"
RECORD_CHECK_NOTE = "A convenience comparison of two records. It is not a legal finding."

NO_FIGURE_NOTE = "This pack carries no figure for any person's portion of the land."

STALE_NOTE = "The evidence this pack rests on has changed since it was issued. Do not rely on it."
SUPERSEDED_NOTE = "A newer pack replaces this one."


def negative_search(register: str, on: date) -> str:
    """The only permitted way to report an empty search result."""
    return f"searched {register} on {on.isoformat()}; no entry found"
