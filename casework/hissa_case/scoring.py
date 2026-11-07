"""Eval scoring: accuracy vs expected codes, Cohen's kappa vs a second (human) label column."""
from pathlib import Path

import yaml

from .models import CaseInput
from .stall import CODES, triage

CASES_DIR = Path(__file__).resolve().parents[1] / "eval" / "cases"


def kappa(a: list[bool], b: list[bool]) -> float | None:
    if len(a) != len(b):
        raise ValueError("length mismatch")
    n = len(a)
    if n == 0:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def load_cases(path: Path = CASES_DIR) -> list[dict]:
    out = []
    for f in sorted(path.glob("*.yaml")):
        d = yaml.safe_load(f.read_text(encoding="utf-8"))
        d["_input"] = CaseInput.model_validate(d["input"])
        out.append(d)
    return out


def score(cases: list[dict]) -> dict:
    sys_codes = {c["id"]: set(triage(c["_input"]).code_names) for c in cases}
    exp = {c["id"]: set(c["expected_codes"]) for c in cases}
    n = len(cases)
    res = {
        "cases": n,
        "set_exact_accuracy": sum(sys_codes[i] == exp[i] for i in exp) / n,
        "label_accuracy": sum((k in sys_codes[i]) == (k in exp[i]) for i in exp for k in CODES) / (n * len(CODES)),
        "route_accuracy": sum(triage(c["_input"]).route.value == c["expected_route"] for c in cases) / n,
    }
    human = [c for c in cases if c.get("human_codes") is not None]
    res["human_labelled"] = len(human)
    if human:
        h = [k in set(c["human_codes"]) for c in human for k in CODES]
        res["kappa_system_vs_human"] = kappa([k in sys_codes[c["id"]] for c in human for k in CODES], h)
        res["kappa_expected_vs_human"] = kappa([k in exp[c["id"]] for c in human for k in CODES], h)
    return res
