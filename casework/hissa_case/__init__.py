"""Heir graph builder, stall-code classifier and synthetic family generator."""
import sys
from pathlib import Path

_rules = Path(__file__).resolve().parents[2] / "rules"
if str(_rules) not in sys.path:  # hissa_rules is read-only and not installable (package = false)
    sys.path.append(str(_rules))

from .graph import GraphResult, Issue, IssueCode, build_graph  # noqa: E402
from .models import CaseInput  # noqa: E402
from .stall import Route, StallCode, Triage, classify, triage  # noqa: E402

__all__ = ["CaseInput", "GraphResult", "Issue", "IssueCode", "Route", "StallCode", "Triage",
           "build_graph", "classify", "triage"]
