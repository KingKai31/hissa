"""Synthetic guidance + sale-deed generator (MH / KA ranges, under-declaration noise). Seeded, deterministic."""
from __future__ import annotations
import numpy as np
import pandas as pd

REF = pd.Timestamp("2026-01-01")      # guidance effective date ("now")
SPEC = {  # state: (n_talukas, villages/taluka, dry guidance INR/ha range, annual guidance revision)
    "MH": (8, 9, (6e5, 4e6), 0.05),
    "KA": (6, 8, (4e5, 3e6), 0.06),
}


def generate(seed: int = 0, n_comps: int = 2600, years: float = 6.0, underdecl_share: float = 0.35,
             mkt_growth: float = 0.08, size_beta: float = 0.10, village_sd: float = 0.25,
             noise_sd: float = 0.20):
    """Returns (guidance_df, comps_df) in the CSV schemas of hissa_value.schemas."""
    rng = np.random.default_rng(seed)
    grows, vill = [], []
    for st, (nt, vpt, (lo, hi), rev) in SPEC.items():
        for t in range(nt):
            tal = f"{st.lower()}-taluka-{t}"
            tal_mult = rng.lognormal(0, 0.3)
            for v in range(vpt):
                name = f"{tal}-v{v}"
                dry = float(np.clip(rng.uniform(lo, hi) * tal_mult, lo * 0.5, hi * 1.5))
                prem = float(rng.lognormal(np.log(1.4), village_sd))   # market/guidance premium
                w = float(rng.lognormal(0, 0.9))                       # deal activity
                vill.append((st, tal, name, dry, prem, w, rev))
                for lc, mult in (("dry", 1.0), ("irrigated", rng.uniform(1.15, 1.5))):
                    grows.append(dict(state=st.lower(), taluka=tal, village=name, land_class=lc,
                                      rate_per_ha=round(dry * mult, 0), annual_revision=rev,
                                      effective_date=REF))
    guidance = pd.DataFrame(grows)
    gmap = {(r.village, r.land_class): r.rate_per_ha for r in guidance.itertuples()}
    w = np.array([v[5] for v in vill]); w /= w.sum()
    vi = rng.choice(len(vill), size=n_comps, p=w)
    days = rng.integers(0, int(years * 365), n_comps)
    dates = REF - pd.to_timedelta(days, unit="D")
    area = np.clip(rng.lognormal(np.log(1.2), 0.8, n_comps), 0.1, 20.0)
    irr = rng.random(n_comps) < 0.35
    rows = []
    for k in range(n_comps):
        st, tal, name, _, prem, _, rev = vill[vi[k]]
        lc = "irrigated" if irr[k] else "dry"
        g_now = gmap[(name, lc)]
        yrs = days[k] / 365.25
        true_rate = (g_now * prem * (1 + mkt_growth) ** (-yrs) * area[k] ** (-size_beta)
                     * rng.lognormal(0, noise_sd))
        decl = rng.uniform(0.6, 0.95) if rng.random() < underdecl_share else 1.0
        consideration = true_rate * area[k] * decl
        g_then = g_now * (1 + rev) ** (-yrs) * area[k]
        rows.append(dict(state=st.lower(), taluka=tal, village=name, survey=f"{rng.integers(1, 400)}/{rng.integers(1, 9)}",
                         date=dates[k], area_ha=round(float(area[k]), 3), land_class=lc,
                         consideration=round(consideration, 0),
                         market_value_stamp=round(max(consideration, g_then), 0)))
    comps = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)
    return guidance, comps
