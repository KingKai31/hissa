"""Hissa MCP server (package hissa_mcp)."""
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
for _p in ("rules", "valuation", "intake/src"):  # sibling packages, imported read-only
    _d = str(_ROOT / _p)
    if _d not in sys.path:
        sys.path.append(_d)
