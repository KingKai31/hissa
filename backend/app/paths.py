"""Make the sibling packages importable (they are package=false / read-only siblings)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in ("rules", "casework", "packets", "valuation", "voice", "intake/src", "mcp_server"):
    _d = str(ROOT / _p)
    if _d not in sys.path:
        sys.path.append(_d)
