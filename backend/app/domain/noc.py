"""Single-name NOC gate.

Responsible for: refusing any packet that transfers to one heir only.
Must not: offer a single-name packet as a feature; the only paths are a
registered relinquishment or a court order already in the file.
"""

from dataclasses import dataclass
from enum import StrEnum

from .lifecycle_refusals import SINGLE_NAME_NOC_REFUSED, LifecycleRefusal


class SingleNameBasis(StrEnum):
    """The instrument that makes a single-name packet permissible."""

    COURT_ORDER = "court_order"
    REGISTERED_RELINQUISHMENT = "registered_relinquishment"


@dataclass(frozen=True)
class NocEvidence:
    """What is already in the file."""

    registered_relinquishment_on_file: bool = False
    court_order_on_file: bool = False


def authorise_single_name_packet(evidence: NocEvidence) -> SingleNameBasis:
    """Return the basis for a single-name packet, or refuse."""
    if evidence.court_order_on_file:
        return SingleNameBasis.COURT_ORDER
    if evidence.registered_relinquishment_on_file:
        return SingleNameBasis.REGISTERED_RELINQUISHMENT
    raise LifecycleRefusal(
        SINGLE_NAME_NOC_REFUSED,
        "single-name transfer needs a registered relinquishment or a court order in the file",
    )
