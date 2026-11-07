import random

import pytest
from hissa_case.generator import FEATURES, LEX, generate_case
from hissa_case.graph import build_graph
from hissa_case.names import skeleton
from hissa_case.stall import triage
from hissa_rules.models import State


def test_deterministic():
    a = generate_case(7, State.MH, ("migrant", "multigen"), "native")
    b = generate_case(7, State.MH, ("migrant", "multigen"), "native")
    assert a == b
    assert a.input.model_dump_json() != generate_case(8, State.MH, ("migrant", "multigen"), "native").input.model_dump_json()


def test_unknown_feature():
    with pytest.raises(ValueError):
        generate_case(1, State.MH, ("bogus",))


@pytest.mark.parametrize("st", ["MH", "KA"])
def test_lexicon_scripts_agree(st):
    for kind in "mfs":
        for latin, native in LEX[st][kind]:
            assert skeleton(latin) == skeleton(native) != "", (latin, native)


def test_scripts_present():
    mh = generate_case(3, State.MH, (), "native").input.family.deceased.name
    ka = generate_case(3, State.KA, (), "native").input.family.deceased.name
    assert any("ऀ" <= c <= "ॿ" for c in mh)
    assert any("ಀ" <= c <= "೿" for c in ka)
    assert generate_case(3, State.MH, (), "latin").input.family.deceased.name.isascii()


def test_sweep_classifier_matches_construction():
    rng = random.Random(0)
    for seed in range(300):
        feats = tuple(f for f in FEATURES if rng.random() < 0.25)
        st = rng.choice([State.MH, State.KA])
        g = generate_case(seed, st, feats, rng.choice(["latin", "native"]))
        assert build_graph(g.input).ok, (seed, feats)
        t = triage(g.input)
        assert t.code_names == g.expected_codes, (seed, st, feats, t.codes)
        assert t.route.value == g.expected_route, (seed, st, feats, t.reasons)
