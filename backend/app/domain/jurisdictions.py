"""Registered jurisdictions: every Indian state and union territory.

Responsible for: the closed list of 28 states and 8 union territories and name normalisation.
Must not: carry law, claim coverage, or default an unrecognised name to anything.
"""
STATES: tuple[str, ...] = (
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
    "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana",
    "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
)
UNION_TERRITORIES: tuple[str, ...] = (
    "Andaman and Nicobar Islands", "Chandigarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi",
    "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry",
)
ALL_JURISDICTIONS: tuple[str, ...] = STATES + UNION_TERRITORIES
SIXTH_SCHEDULE_STATES: frozenset[str] = frozenset({"Assam", "Meghalaya", "Tripura", "Mizoram"})
_BY_KEY = {" ".join(n.casefold().split()): n for n in ALL_JURISDICTIONS}


def canonical_state(name: str) -> str | None:
    """Return the canonical jurisdiction name, or None if unregistered."""
    return _BY_KEY.get(" ".join(name.casefold().split()))
