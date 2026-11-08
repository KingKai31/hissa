"""Value band for the lendability card. Real data if present, else synthetic (flagged).
Data dir: VALUATION_DATA_DIR if set, else data/raw (git-ignored)."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from . import paths


@lru_cache(maxsize=4)
def _model(data_dir: str):
    from hissa_value import ValuationModel
    g, c = Path(data_dir) / "guidance.csv", Path(data_dir) / "comps.csv"
    if g.exists() and c.exists():
        return ValuationModel(g, c), ("synthetic" if (Path(data_dir) / "SYNTHETIC").exists() else "real")
    from hissa_value.synth import generate
    return ValuationModel(*generate(seed=0, n_comps=1500)), "synthetic"


def band(state: str, taluka: str, village: str, area_ha, irrigated: bool, **kw):
    """Returns (Valuation | None, data_source). None when the parcel area is unknown."""
    m, src = _model(os.environ.get("VALUATION_DATA_DIR") or str(paths.ROOT / "data" / "raw"))
    if not area_ha or area_ha <= 0:
        return None, src
    return m.valuate(state, taluka, village, float(area_ha), bool(irrigated), **kw), src
