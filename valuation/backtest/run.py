"""Backtest: temporal split + leave-one-village-out. `python -m backtest.run [--seed N] [--out DIR]`

Uses data/raw/{guidance,comps}.csv if present (never committed), else synthetic data.
Actual = deed consideration per parcel. Metrics are over answered (non-abstained) cases; the baseline
("guidance value alone", valued at the sale date) is shown on the same subset and on all cases.
"""
from __future__ import annotations
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
from hissa_value import ValuationModel, load_real
from hissa_value.synth import generate

OVER = 1.20


def _eval(model: ValuationModel, test: pd.DataFrame) -> dict:
    rows = []
    for r in test.itertuples():
        v = model.valuate(r.state, r.taluka, r.village, r.area_ha, r.land_class == "irrigated", r.date)
        g = model.guidance_value(r.state, r.taluka, r.village, r.land_class, r.area_ha, r.date)
        rows.append((v.grade, v.p10, v.p50, v.p90, g, r.consideration))
    return rows


def _summ(rows) -> dict:
    n = len(rows)
    ans = [r for r in rows if r[0] != "ABSTAIN"]
    out = {"n": n, "answered": len(ans), "abstain_rate": 1 - len(ans) / n if n else None}
    if ans:
        a = np.array([[r[1], r[2], r[3], r[4], r[5]] for r in ans], float)
        p10, p50, p90, g, act = a.T
        out["grades"] = {k: sum(r[0] == k for r in ans) for k in "ABC"}
        out["p10_breach_rate"] = float((act < p10).mean())          # target ~0.10
        out["p90_exceed_rate"] = float((act > p90).mean())          # target ~0.10
        out["coverage_p10_p90"] = float(((act >= p10) & (act <= p90)).mean())
        out["overestimate_rate"] = float((p50 > OVER * act).mean())
        out["lender_overestimate_rate"] = float((p10 > OVER * act).mean())
        out["median_band_width"] = float(np.median((p90 - p10) / p50))
        gm = ~np.isnan(g)
        out["baseline_same_subset"] = {
            "p10_breach_rate": float((act[gm] < g[gm]).mean()),
            "overestimate_rate": float((g[gm] > OVER * act[gm]).mean()),
            "median_band_width": 0.0, "abstain_rate": 0.0}
    gall = np.array([r[4] if r[4] is not None else np.nan for r in rows], float)
    act_all = np.array([r[5] for r in rows], float)
    gm = ~np.isnan(gall)
    out["baseline_all"] = {"p10_breach_rate": float((act_all[gm] < gall[gm]).mean()),
                           "overestimate_rate": float((gall[gm] > OVER * act_all[gm]).mean()),
                           "median_band_width": 0.0, "abstain_rate": 0.0}
    return out


def temporal(guidance, comps, frac=0.7, rules=None) -> dict:
    comps = comps.sort_values("date").reset_index(drop=True)
    k = int(len(comps) * frac)
    train, test = comps.iloc[:k], comps.iloc[k:]
    m = ValuationModel(guidance, train, rules)
    res = _summ(_eval(m, test))
    res.update(train_n=len(train), test_n=len(test), g_est=m.g_raw, beta=m.beta)
    return res


def lovo(guidance, comps, min_comps=3, rules=None) -> dict:
    rows = []
    vs = comps["village"].value_counts()
    for v in vs[vs >= min_comps].index:
        m = ValuationModel(guidance, comps[comps["village"] != v], rules)
        rows += _eval(m, comps[comps["village"] == v])
    res = _summ(rows)
    res["villages"] = int((vs >= min_comps).sum())
    return res


LEGACY = dict(shrink=1.0, mid_p=0.5, p90_cap=None, hard_floor=True)   # pre-session-13 behaviour


def _one(label, guidance, comps, rules=None) -> dict:
    return {"data": label, "n_comps": len(comps), "temporal_split": temporal(guidance, comps, rules=rules),
            "leave_one_village_out": lovo(guidance, comps, rules=rules)}


def run(seed: int = 0, raw_dir: str = "../data/raw") -> dict:
    """Real and synthetic are always reported separately; real is None if data/raw has no files."""
    real = load_real(raw_dir)
    g, c = generate(seed)
    return {"real": _one("real", *real) if real else None,
            "synthetic": _one(f"synthetic(seed={seed})", g, c),
            "synthetic_legacy_rules": _one(f"synthetic(seed={seed}) LEGACY rules", g, c, LEGACY)}


def to_markdown(rep: dict) -> str:
    cols = [("answered", "Answered"), ("abstain_rate", "Abstain rate"), ("p10_breach_rate", "Sales below P10 (target .10)"),
            ("coverage_p10_p90", "P10-P90 coverage (target .80)"), ("overestimate_rate", "Overestimate >20% (P50)"),
            ("lender_overestimate_rate", "Overestimate >20% (lender P10)"),
            ("median_band_width", "Median band width (P90-P10)/P50")]
    L = ["# Valuation backtest", ""]
    if rep.get("real") is None:
        L += ["## Real data: NOT AVAILABLE (portals blocked; see docs/state/session-13.md)", ""]
    for key in ("real", "synthetic", "synthetic_legacy_rules"):
        sec = rep.get(key)
        if not sec:
            continue
        L += [f"## {sec['data']} ({sec['n_comps']} comps)", ""]
        for k2, title in (("temporal_split", "Temporal split (train oldest 70%, test newest 30%)"),
                          ("leave_one_village_out", "Leave-one-village-out")):
            r = sec[k2]
            L += [f"### {title}", "", "| Method | " + " | ".join(c[1] for c in cols) + " |", "|---|" + "---|" * len(cols)]
            L.append("| Band | " + " | ".join(_f(r.get(c[0])) for c in cols) + " |")
            for bk, name in (("baseline_same_subset", "Guidance alone (same cases)"), ("baseline_all", "Guidance alone (all cases)")):
                b = r.get(bk)
                if b:
                    L.append(f"| {name} | - | {_f(b['abstain_rate'])} | {_f(b['p10_breach_rate'])} | - | "
                             f"{_f(b['overestimate_rate'])} | {_f(b['overestimate_rate'])} | {_f(b['median_band_width'])} |")
            L += ["", f"Grades: {r.get('grades')}; n={r['n']}", ""]
    return chr(10).join(L)


def _f(x):
    return "-" if x is None else (f"{x:.3f}" if isinstance(x, float) else str(x))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--raw", default="../data/raw")
    ap.add_argument("--out", default="backtest/reports")
    a = ap.parse_args()
    rep = run(a.seed, a.raw)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(rep, indent=2))
    (out / "report.md").write_text(to_markdown(rep))
    print(to_markdown(rep))
