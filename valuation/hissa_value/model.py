"""Valuation band: guidance floor + time/class/size-adjusted comps + grouped split-conformal P10-P90.

Everything is modelled as log(price_per_ha / guidance_now_per_ha) ("ratio"), per comp.
"""
from __future__ import annotations
from dataclasses import dataclass, field
import math
import numpy as np
import pandas as pd
from .schemas import load_guidance, load_comps

GRADE_RULES = dict(
    min_comps=5,          # below -> ABSTAIN
    a_min_comps=10,       # grade A needs >= this many comps ...
    a_max_ratio=1.8,      # ... and P90/P10 <= this
    b_max_ratio=2.0,      # grade B: P90/P10 <= this (and not A)
    abstain_ratio=2.5,    # P90/P10 above -> ABSTAIN; between b_max and this -> C
    area_mismatch=0.10,   # |area - record_area| / record_area above -> ABSTAIN
    sigma_min=0.05,       # floor on local dispersion
    beta_max=0.5,         # cap on plot-size elasticity
    shrink=0.7,           # weight on comps-based point vs guidance floor (1 = no shrink)
    mid_p=0.20,           # conformal quantile used for the headline P50 (<0.5 = conservative)
    p90_cap=1.8,          # cap on P90/P50 (None = off)
    hard_floor=False,     # True: point/P50 never below guidance; False: comps may pull it below
    p10_scale=1.0,        # lender P10 multiplier (<=1)
)
LO_P, HI_P = 0.10, 0.90


@dataclass
class Valuation:
    grade: str                      # A | B | C | ABSTAIN
    p10: float | None
    p50: float | None
    p90: float | None
    floor: float | None             # guidance value
    n_comps: int
    pool: str                       # village | taluka | none
    reasons: list[str] = field(default_factory=list)

    @property
    def lender_value(self) -> float | None:
        """Lender sees P10 only; nothing when abstaining."""
        return None if self.grade == "ABSTAIN" else self.p10

    def as_dict(self) -> dict:
        d = dict(self.__dict__)
        d["lender_value"] = self.lender_value
        return d


def assign_grade(n: int, ratio: float, g: dict = GRADE_RULES) -> str:
    if n < g["min_comps"] or ratio > g["abstain_ratio"]:
        return "ABSTAIN"
    if n >= g["a_min_comps"] and ratio <= g["a_max_ratio"]:
        return "A"
    if ratio <= g["b_max_ratio"]:
        return "B"
    return "C"


def _conformal_q(scores: np.ndarray, p: float, upper: bool) -> float:
    s = np.sort(scores)
    n = len(s)
    if upper:
        return float(s[min(math.ceil((n + 1) * p), n) - 1])
    return float(s[max(math.floor((n + 1) * p), 1) - 1])


class ValuationModel:
    def __init__(self, guidance, comps, rules: dict | None = None):
        self.rules = {**GRADE_RULES, **(rules or {})}
        self.guidance = load_guidance(guidance)
        comps = load_comps(comps)
        self.ref = self.guidance["effective_date"].max()
        self._gd = {(r.state, r.taluka, r.village, r.land_class): (r.rate_per_ha, r.annual_revision)
                    for r in self.guidance.itertuples()}
        look = [self._gd.get((r.state, r.taluka, r.village, r.land_class), (np.nan, 0.0))
                for r in comps.itertuples()]
        rate = np.array([x[0] for x in look])
        rev = np.array([x[1] for x in look])
        ok = ~np.isnan(rate)
        self.dropped_no_guidance = int((~ok).sum())
        c = comps[ok].reset_index(drop=True)
        self.c = c
        self.state = c["state"].to_numpy()
        self.taluka = c["taluka"].to_numpy()
        self.village = c["village"].to_numpy()
        self.t = ((c["date"] - self.ref).dt.days / 365.25).to_numpy()   # years rel. to ref (<=0)
        self.area = c["area_ha"].to_numpy()
        self.y = np.log(c["consideration"].to_numpy() / self.area / rate[ok])
        self.rev = rev[ok]
        self._fit_adjustments()
        self._calibrate()

    # -- adjustments -------------------------------------------------------
    def _demean(self, x: np.ndarray) -> np.ndarray:
        s = pd.Series(x)
        return (s - s.groupby(self.village).transform("mean")).to_numpy()

    def _fit_adjustments(self):
        vc = pd.Series(self.village)
        m = (vc.map(vc.value_counts()) >= 2).to_numpy()
        self.g_raw, self.beta = 0.0, 0.0
        if m.sum() >= 10:
            xt, yd = self._demean(self.t)[m], self._demean(self.y)[m]
            if (xt ** 2).sum() > 0:
                self.g_raw = math.exp((xt * yd).sum() / (xt ** 2).sum()) - 1
            # remove time trend, then plot-size elasticity (rate ~ area^-beta)
            y2 = self.y - math.log1p(max(self.g_raw, 0.0)) * self.t
            xa, ya = self._demean(np.log(self.area))[m], self._demean(y2)[m]
            if (xa ** 2).sum() > 0:
                self.beta = float(np.clip(-(xa * ya).sum() / (xa ** 2).sum(), 0, self.rules["beta_max"]))

    def _growth(self, idx):
        """Annual growth per comp: estimated trend, floored at 0, capped at the guidance revision rate."""
        return np.clip(np.minimum(self.g_raw, self.rev[idx]), 0.0, None)

    # -- core estimate -----------------------------------------------------
    def _estimate(self, state, taluka, village, vt, area, exclude_village=False):
        """vt: valuation time in years rel. ref. Returns (point_log, sigma, n, pool) or None."""
        m_t = (self.state == state) & (self.taluka == taluka)
        m_v = m_t & (self.village == village)
        if exclude_village:
            m_t, m_v = m_t & ~m_v, np.zeros(len(m_t), bool)
        if m_v.sum() >= self.rules["min_comps"]:
            idx, pool = np.flatnonzero(m_v), "village"
        else:
            idx, pool = np.flatnonzero(m_t), "taluka"
        n = len(idx)
        if n == 0:
            return None
        adj = (self.y[idx] + np.log1p(self._growth(idx)) * (vt - self.t[idx])
               + self.beta * (np.log(self.area[idx]) - math.log(area)))
        sigma = max(float(adj.std(ddof=1)) if n > 1 else 0.0, self.rules["sigma_min"])
        return float(np.median(adj)), sigma, n, pool

    @staticmethod
    def _floor_log(rev, vt):
        """log(guidance at valuation time / guidance now); vt<=0 years."""
        return math.log1p(rev) * vt

    def _calibrate(self):
        """Grouped conformal: each training comp is predicted from comps of OTHER villages only,
        so scores reflect generalisation to a village the model has not seen."""
        scores = []
        for i in range(len(self.y)):
            e = self._estimate(self.state[i], self.taluka[i], self.village[i], self.t[i],
                               self.area[i], exclude_village=True)
            if e is None or e[2] < self.rules["min_comps"]:
                continue
            fl = self._floor_log(self.rev[i], self.t[i])
            pt = fl + self.rules["shrink"] * ((max(e[0], fl) if self.rules["hard_floor"] else e[0]) - fl)
            scores.append((self.y[i] - pt) / e[1])
        self.n_cal = len(scores)
        if self.n_cal < 20:
            self.q_lo = self.q_hi = self.q_mid = None
            return
        s = np.array(scores)
        self.q_lo = _conformal_q(s, LO_P, upper=False)
        self.q_hi = _conformal_q(s, HI_P, upper=True)
        self.q_mid = _conformal_q(s, self.rules["mid_p"], upper=False) if self.rules["mid_p"] < 0.5             else float(np.median(s))

    # -- public ------------------------------------------------------------
    def _vt(self, when):
        return 0.0 if when is None else min((pd.Timestamp(when) - self.ref).days / 365.25, 0.0)

    def guidance_value(self, state, taluka, village, land_class, area_ha, when=None):
        """Guidance value of a parcel (the floor), deflated to `when` by the revision rate."""
        g = self._gd.get((state.lower(), taluka.lower(), village.lower(), land_class))
        if g is None:
            return None
        return g[0] * area_ha * math.exp(self._floor_log(g[1], self._vt(when)))

    def valuate(self, state, taluka, village, area_ha, irrigated, when=None, *, record_area_ha=None,
                nonag_flag=False, title_unresolved=False) -> Valuation:
        r = self.rules
        state, taluka, village = state.lower(), taluka.lower(), village.lower()
        lc = "irrigated" if irrigated else "dry"
        vt = self._vt(when)
        reasons = []
        if nonag_flag:
            reasons.append("non-agricultural/peri-urban flag")
        if title_unresolved:
            reasons.append("unresolved title")
        if record_area_ha and abs(area_ha - record_area_ha) / record_area_ha > r["area_mismatch"] + 1e-9:
            reasons.append("area mismatch >10%")
        g = self._gd.get((state, taluka, village, lc))
        if g is None:
            return Valuation("ABSTAIN", None, None, None, None, 0, "none",
                             reasons + ["no guidance rate for village/class"])
        rate, rev = g
        floor_log = self._floor_log(rev, vt)
        floor = rate * area_ha * math.exp(floor_log)
        e = self._estimate(state, taluka, village, vt, area_ha)
        if e is None or self.q_lo is None:
            return Valuation("ABSTAIN", None, floor, None, floor, 0 if e is None else e[2],
                             "none" if e is None else e[3],
                             reasons + ["comps <5" if e is None else "calibration unavailable"])
        pt, sigma, n, pool = e
        pt = floor_log + r["shrink"] * ((max(pt, floor_log) if r["hard_floor"] else pt) - floor_log)
        base = rate * area_ha
        p10, p50, p90 = (base * math.exp(pt + q * sigma) for q in (self.q_lo, self.q_mid, self.q_hi))
        if r["hard_floor"]:
            p50 = max(p50, floor)
        p10 = min(p10 * r["p10_scale"], p50)
        ratio = max(p90, p50) / p10          # grade/abstain on the UNcapped band
        if r["p90_cap"]:
            p90 = min(p90, r["p90_cap"] * p50)
        p90 = max(p90, p50)
        if n < r["min_comps"]:
            reasons.append("comps <5")
        if ratio > r["abstain_ratio"]:
            reasons.append(f"P90/P10 {ratio:.2f} > {r['abstain_ratio']}")
        grade = "ABSTAIN" if reasons else assign_grade(n, ratio, r)
        if grade != "ABSTAIN":
            reasons.append(f"{n} comps ({pool} pool), P90/P10 {ratio:.2f}")
        return Valuation(grade, p10, p50, p90, floor, n, pool, reasons)
