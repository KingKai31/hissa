"""Valuation metrics: reruns the package's own backtest (temporal split + leave-one-village-out) with CIs.

Data: data/raw/{guidance,comps}.csv if present (real, never committed), else the synthetic generator. The
label follows whatever the backtest actually loaded."""
from __future__ import annotations

import sys

from . import paths
from .stats import prop

SEEDS = (0, 1, 2, 3, 4)


def _backtest():
    sys.path.insert(0, str(paths.ROOT / "valuation"))
    try:
        from backtest import run as bt
    finally:
        sys.path.remove(str(paths.ROOT / "valuation"))
    return bt


def _label(rep: dict) -> str:
    return "real" if rep["data"] == "real" else "synthetic"


def _metrics(tag: str, title: str, r: dict, data: str, seed: int) -> list[dict]:
    n, a = r["n"], r["answered"]
    k = lambda rate, m: round(rate * m)  # noqa: E731
    base = r.get("baseline_same_subset") or {}
    note = f"seed {seed}; {a} answered of {n}. "
    return [
        prop(f"val.{tag}.p10_breach", f"{title}: actual sale below the P10 value shown to lender", "valuation", data,
             k(r["p10_breach_rate"], a), a, target=0.10, good="low",
             note=note + f"Target 10%. Guidance-value-alone baseline on the same cases: {base.get('p10_breach_rate', float('nan')):.1%}."),
        prop(f"val.{tag}.coverage", f"{title}: actual sale inside P10-P90 band", "valuation", data,
             k(r["coverage_p10_p90"], a), a, target=0.80, good="high", note=note + "Nominal 80%."),
        prop(f"val.{tag}.overest", f"{title}: P10 overestimates actual by >20%", "valuation", data,
             k(r["overestimate_rate"], a), a, good="low", note=note),
        prop(f"val.{tag}.abstain", f"{title}: model abstains (no value shown)", "valuation", data,
             n - a, n, good="low", note=note + "Abstaining is deliberate (too few comps / wide band); not an error."),
    ]


def run() -> tuple[list[dict], dict]:
    bt = _backtest()
    out, raw = [], {}
    for seed in SEEDS:
        rep = bt.run(seed, str(paths.ROOT / "data" / "raw"))
        raw[seed] = rep
        data = _label(rep)
        if seed == 0:
            out += _metrics("temporal", "Temporal split", rep["temporal_split"], data, seed)
            out += _metrics("lovo", "Leave-one-village-out", rep["leave_one_village_out"], data, seed)
        if data == "real":  # real data has no seed dimension
            break
    if _label(raw[0]) == "synthetic":
        # pooled over 5 data seeds: how stable is the headline number?
        a = k = 0
        base_k = 0
        for rep in raw.values():
            t = rep["temporal_split"]
            a += t["answered"]
            k += round(t["p10_breach_rate"] * t["answered"])
            base_k += round(t["baseline_same_subset"]["p10_breach_rate"] * t["answered"])
        out.append(prop("val.pooled.p10_breach", "Temporal split pooled over 5 synthetic data seeds: P10 breach",
                        "valuation", "synthetic", k, a, target=0.10, good="low",
                        note=f"Seeds {SEEDS}; test sets overlap only in generator, not in rows. Baseline (guidance alone) "
                             f"{base_k / a:.1%}."))
        out.append(prop("val.pooled.baseline_breach", "Guidance-alone baseline pooled over 5 seeds: below-value rate",
                        "valuation", "synthetic", base_k, a, good="low",
                        note="Same answered cases; the lender-facing alternative to Hissa's P10."))
    return out, raw


def band_rows(seed: int = 0, take: int = 140) -> dict:
    """Per-case P10/P50/P90 vs actual for the temporal-split test set (for the band chart)."""
    bt = _backtest()
    from hissa_value import ValuationModel, load_real
    from hissa_value.synth import generate

    real = load_real(str(paths.ROOT / "data" / "raw"))
    guidance, comps = real if real else generate(seed)
    comps = comps.sort_values("date").reset_index(drop=True)
    k = int(len(comps) * 0.7)
    m = ValuationModel(guidance, comps.iloc[:k])
    rows = []
    for r in comps.iloc[k:].itertuples():
        v = m.valuate(r.state, r.taluka, r.village, r.area_ha, r.land_class == "irrigated", r.date)
        if v.grade != "ABSTAIN":
            rows.append({"p10": v.p10, "p50": v.p50, "p90": v.p90, "actual": float(r.consideration), "grade": v.grade})
    rows.sort(key=lambda x: x["p50"])
    step = max(1, len(rows) // take)
    sample = rows[::step][:take]
    return {"data": "real" if real else f"synthetic(seed={seed})", "n_answered": len(rows), "sample": sample,
            "inside": sum(x["p10"] <= x["actual"] <= x["p90"] for x in sample), "shown": len(sample)}
