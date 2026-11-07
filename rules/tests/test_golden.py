from fractions import Fraction
from pathlib import Path

import pytest
import yaml

from hissa_rules import FamilyCase, compute
from hissa_rules.models import Status
from hissa_rules.tables import load_tables

GOLDEN = sorted((Path(__file__).parent / "golden").glob("*.yaml"))


def test_at_least_25_cases():
    assert len(GOLDEN) >= 25


@pytest.mark.parametrize("path", GOLDEN, ids=lambda p: p.stem)
def test_golden(path):
    g = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert g["advocate_reviewed"] is False and g["reasoning"].strip()
    res = compute(FamilyCase.model_validate(g["case"]))
    exp = g["expected"]
    assert res.status.value == exp["status"]
    if res.status == Status.UNDETERMINED:
        assert res.reason_codes == sorted(exp["reasons"])
        assert res.shares == []
        return
    assert {s.person_id: s.share for s in res.shares} == {k: Fraction(v) for k, v in exp["shares"].items()}
    assert sorted(a.code for a in res.assumptions) == sorted(exp.get("assumptions", []))
    assert sorted(s.person_id for s in res.shares if s.is_minor) == sorted(exp.get("minors", []))
    for r in exp.get("rules", []):
        assert r in res.rule_ids and r in res.citations


def test_rule_tables_well_formed():
    t = load_tables()
    assert all(r.signed_off is False and r.citation and r.text for r in t.values())
    for rid in ("STATE_AMEND_MH_1994", "STATE_AMEND_KA_1994", "HSA_S6_PRIOR_PARTITION"):
        assert rid in t
    assert str(t["STATE_AMEND_MH_1994"].effective_from) == "1994-06-22"
    assert str(t["STATE_AMEND_KA_1994"].effective_from) == "1994-07-30"
