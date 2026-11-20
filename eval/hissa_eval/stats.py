"""Confidence intervals and the metric record every evaluation returns."""
from __future__ import annotations

import math
import random
from typing import Optional

Z95 = 1.959963984540054


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion."""
    if n <= 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def bootstrap_ci(xs: list[float], stat=None, boots: int = 2000, seed: int = 0) -> tuple[float, float]:
    """Percentile bootstrap 95% CI (default statistic: median)."""
    if not xs:
        return (float("nan"), float("nan"))
    stat = stat or (lambda v: sorted(v)[len(v) // 2] if len(v) % 2 else sum(sorted(v)[len(v) // 2 - 1:len(v) // 2 + 1]) / 2)
    r = random.Random(seed)
    n = len(xs)
    s = sorted(stat([xs[r.randrange(n)] for _ in range(n)]) for _ in range(boots))
    return (s[int(0.025 * boots)], s[int(0.975 * boots) - 1])


def prop(id: str, name: str, component: str, data: str, k: int, n: int, note: str = "",
         target: Optional[float] = None, good: str = "high") -> dict:
    """A proportion metric: k successes of n, Wilson 95% CI. `good` = which direction is better."""
    lo, hi = wilson(k, n)
    return {"id": id, "name": name, "component": component, "data": data, "kind": "proportion",
            "k": k, "n": n, "value": (k / n if n else None), "ci95": [lo, hi], "ci_method": "Wilson",
            "unit": "fraction", "good": good, "target": target, "note": note}


def scalar(id: str, name: str, component: str, data: str, value: float, ci: tuple[float, float], n: int,
           unit: str, ci_method: str, note: str = "", good: str = "low") -> dict:
    return {"id": id, "name": name, "component": component, "data": data, "kind": "scalar", "n": n,
            "value": value, "ci95": [ci[0], ci[1]], "ci_method": ci_method, "unit": unit, "good": good,
            "target": None, "note": note}
