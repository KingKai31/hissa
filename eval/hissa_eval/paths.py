"""Read-only imports of the sibling packages (never modified, never installed)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in ("rules", "casework", "intake/src", "valuation", "voice", "lyzr_flows", "packets", "mcp_server", "scripts"):
    _d = str(ROOT / _p)
    if _d not in sys.path:
        sys.path.append(_d)
