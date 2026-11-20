"""Succession-engine correctness: golden cases + property tests (invariants over random family trees)."""
from __future__ import annotations

import sys
from fractions import Fraction

import yaml

from . import paths
from .stats import prop

SYN = "synthetic"


def golden() -> list[dict]:
    from hissa_rules import FamilyCase, compute
    from hissa_rules.models import Status

    files = sorted((paths.ROOT / "rules" / "tests" / "golden").glob("*.yaml"))
    ok, fails = 0, []
    for f in files:
        g = yaml.safe_load(f.read_text(encoding="utf-8"))
        try:
            res = compute(FamilyCase.model_validate(g["case"]))
            exp = g["expected"]
            good = res.status.value == exp["status"]
            if good and res.status == Status.UNDETERMINED:
                good = res.reason_codes == sorted(exp["reasons"]) and res.shares == []
            elif good:
                good = ({s.person_id: s.share for s in res.shares} == {k: Fraction(v) for k, v in exp["shares"].items()}
                        and sorted(a.code for a in res.assumptions) == sorted(exp.get("assumptions", []))
                        and sorted(s.person_id for s in res.shares if s.is_minor) == sorted(exp.get("minors", []))
                        and all(r in res.rule_ids and r in res.citations for r in exp.get("rules", [])))
        except Exception as e:  # a crash is a failure, recorded
            good = False
            fails.append(f"{f.stem}: {type(e).__name__}")
        if good:
            ok += 1
        elif not any(x.startswith(f.stem) for x in fails):
            fails.append(f.stem)
    return [prop("succession.golden", "Golden cases passed (exact shares, status, assumptions, minors)",
                 "succession engine", SYN, ok, len(files),
                 note="Hand-authored by the engine's author; every case has advocate_reviewed=false, so this "
                      "shows the code does what the table says, NOT that the legal reading is right. "
                      + (f"Failures: {fails}" if fails else "No failures."))]


def properties(n: int = 3000, start: int = 0) -> list[dict]:
    """Same invariants as rules/tests/test_properties.py, over `n` fresh seeded random family trees."""
    rules_dir = str(paths.ROOT / "rules")
    sys.path.insert(0, rules_dir)
    for m in [m for m in sys.modules if m == "tests" or m.startswith("tests.")]:
        del sys.modules[m]
    try:
        from tests import test_properties as tp  # noqa: E402  (read-only reuse of the package's own checks)
        from tests.gen import random_case, shuffled  # noqa: E402
    finally:
        sys.path.remove(rules_dir)
        for m in [m for m in sys.modules if m == "tests" or m.startswith("tests.")]:
            del sys.modules[m]
    from hissa_rules import FamilyCase, compute
    from hissa_rules.models import Status

    ok, computed, undet, fails = 0, 0, 0, []
    for seed in range(start, start + n):
        try:
            case = random_case(seed)
            res = compute(case)
            assert compute(case) == res
            assert compute(shuffled(case, seed)) == res
            if res.status == Status.UNDETERMINED:
                tp._check_undetermined(res)
                undet += 1
            else:
                tp._check_computed(case, res)
                d = case.model_dump()
                for p in d["persons"]:
                    p["is_minor"] = False
                res2 = compute(FamilyCase.model_validate(d))
                assert {s.person_id: s.share for s in res2.shares} == {s.person_id: s.share for s in res.shares}
                computed += 1
            ok += 1
        except Exception as e:
            fails.append(f"seed {seed}: {type(e).__name__}")
    return [prop("succession.property", "Random family trees satisfying all invariants", "succession engine", SYN,
                 ok, n, note=f"Invariants: shares sum to 1, all >0, determinism, input-order independence, "
                             f"trail conservation, equal son/daughter shares, is_minor never changes shares, "
                             f"UNDETERMINED never emits numbers. Of {n}: {computed} computed, {undet} UNDETERMINED. "
                             + (f"Failures (first 5): {fails[:5]}" if fails else "No failures."))]


def run() -> list[dict]:
    return golden() + properties()
