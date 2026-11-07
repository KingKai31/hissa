import re
from collections import defaultdict
from fractions import Fraction

from hypothesis import HealthCheck, given, settings, strategies as st

from hissa_rules import FamilyCase, compute
from hissa_rules.models import Status
from tests.gen import random_case, shuffled

SEEDS = st.integers(min_value=0, max_value=2**40)


def _check_undetermined(res):
    assert res.status == Status.UNDETERMINED
    assert res.shares == [] and res.trail == [] and res.assumptions == []
    assert res.route == "DLSA/advocate" and res.reason_codes
    assert not re.search(r"\b\d+/\d+\b", res.explanation)
    assert not any(isinstance(v, Fraction) for v in res.model_dump().values())


def _check_computed(case, res):
    shares = {s.person_id: s.share for s in res.shares}
    assert sum(shares.values()) == 1
    assert all(v > 0 for v in shares.values())
    assert len({s.explanation for s in res.shares}) == 1  # same text for every heir
    assert all(case_p.alive for case_p in case.persons if case_p.id in shares)  # only living people hold shares
    # trail: each estate fully distributed; dead heirs' shares pass fully down their own branch
    received, estates = defaultdict(Fraction), defaultdict(Fraction)
    assert res.trail[0].decedent_id == case.deceased.id and res.trail[0].estate_fraction == 1
    for step in res.trail:
        assert sum(h.fraction for h in step.heirs) == 1
        estates[step.decedent_id] += step.estate_fraction
        for h in step.heirs:
            received[h.person_id] += step.estate_fraction * h.fraction
    for pid, amt in received.items():
        if pid in shares:
            assert shares[pid] == amt
        else:
            assert estates[pid] == amt  # dead heir's whole share passed on
    assert set(shares) == {p for p in received if p in shares} and set(received) - set(shares) == {
        s.decedent_id for s in res.trail[1:]}
    # son and daughter in the same position get equal shares (when no later deaths muddy the water)
    if len(res.trail) == 1:
        by_parents = defaultdict(list)
        for p in case.persons:
            if p.alive and p.parent_ids and p.id in shares:
                by_parents[frozenset(p.parent_ids)].append(p)
        for group in by_parents.values():
            if len({p.gender for p in group}) == 2:
                assert len({shares[p.id] for p in group}) == 1, [(p.id, shares[p.id]) for p in group]


@settings(max_examples=10_000, deadline=None, database=None, suppress_health_check=list(HealthCheck))
@given(SEEDS)
def test_random_family_trees(seed):
    case = random_case(seed)
    res = compute(case)
    assert compute(case) == res  # deterministic
    assert compute(shuffled(case, seed)) == res  # order of persons / edges irrelevant
    if res.status == Status.UNDETERMINED:
        _check_undetermined(res)
        return
    _check_computed(case, res)
    d = case.model_dump()
    for p in d["persons"]:
        p["is_minor"] = False
    res2 = compute(FamilyCase.model_validate(d))
    assert {s.person_id: s.share for s in res2.shares} == {s.person_id: s.share for s in res.shares}  # is_minor never changes shares
    assert {s.person_id: s.is_minor for s in res.shares} == {
        p.id: p.is_minor for p in case.persons if p.id in {s.person_id for s in res.shares}}


def test_generator_is_meaningful():
    statuses, chains, copar = defaultdict(int), 0, 0
    for seed in range(600):
        case = random_case(seed)
        res = compute(case)
        statuses[res.status] += 1
        if res.status != Status.UNDETERMINED:
            chains += len(res.trail) > 1
            copar += case.property_type.value == "coparcenary"
    assert statuses[Status.COMPUTED] > 100 and statuses[Status.COMPUTED_WITH_ASSUMPTIONS] > 50
    assert chains > 30 and copar > 20
