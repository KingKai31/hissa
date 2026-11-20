import numpy as np
import pandas as pd
import pytest
from hissa_value import ValuationModel, load_guidance, load_comps, load_parcels
from hissa_value.model import assign_grade, GRADE_RULES
from hissa_value.synth import generate
from backtest.run import lovo, temporal


@pytest.fixture(scope="module")
def data():
    return generate(seed=1, n_comps=1500)


@pytest.fixture(scope="module")
def model(data):
    return ValuationModel(*data)


def _rich_village(data, model):
    c = data[1]
    vc = c.groupby(["state", "taluka", "village"]).size().sort_values(ascending=False)
    return vc.index[0]  # (state, taluka, village)


def test_determinism(data):
    g2, c2 = generate(seed=1, n_comps=1500)
    pd.testing.assert_frame_equal(data[1], c2)
    pd.testing.assert_frame_equal(data[0], g2)
    assert not data[1].equals(generate(seed=2, n_comps=1500)[1])


def test_loader_schemas(data):
    g, c = data
    assert load_guidance(g).shape == g.shape
    assert load_comps(c).shape[0] == len(c)
    with pytest.raises(ValueError):
        load_comps(c.drop(columns=["survey"]))
    with pytest.raises(ValueError):
        load_guidance(g.assign(land_class="wet"))
    p = pd.DataFrame([dict(parcel_id="p1", state="MH", taluka="T", village="V", survey="1/1", area_ha=1.0,
                           record_area_ha=1.0, irrigated="true", distance_km=3, nonag_flag="0",
                           title_unresolved="no", valuation_date="2026-01-01")])
    out = load_parcels(p)
    assert out.irrigated[0] and not out.nonag_flag[0] and out.state[0] == "mh"


def test_output_has_range_grade_reasons(model, data):
    st, tal, vil = _rich_village(data, model)
    v = model.valuate(st, tal, vil, 1.0, False)
    assert v.grade in "ABC" and v.reasons
    assert v.floor <= v.p50 and v.p10 <= v.p50 <= v.p90 and v.p10 > 0
    assert v.lender_value == v.p10


@pytest.mark.parametrize("kw,reason", [
    (dict(nonag_flag=True), "non-agricultural"),
    (dict(title_unresolved=True), "title"),
    (dict(record_area_ha=1.2), "area mismatch"),      # 1.0 vs 1.2 -> 16.7%
])
def test_hard_abstain_rules(model, data, kw, reason):
    st, tal, vil = _rich_village(data, model)
    v = model.valuate(st, tal, vil, 1.0, False, **kw)
    assert v.grade == "ABSTAIN" and v.lender_value is None
    assert any(reason in r for r in v.reasons)


def test_area_mismatch_boundary(model, data):
    st, tal, vil = _rich_village(data, model)
    ok = model.valuate(st, tal, vil, 1.10, False, record_area_ha=1.0)   # exactly 10% -> allowed
    bad = model.valuate(st, tal, vil, 1.11, False, record_area_ha=1.0)
    assert "area mismatch >10%" not in ok.reasons and bad.grade == "ABSTAIN"


def test_abstain_few_comps_and_unknown_village(data):
    g, c = data
    st, tal, vil = c.iloc[0][["state", "taluka", "village"]]
    tiny = c[(c.taluka == tal)].head(3)
    m = ValuationModel(g, pd.concat([tiny, c[c.taluka != tal]]))
    v = m.valuate(st, tal, vil, 1.0, False)
    assert v.grade == "ABSTAIN" and any("comps <5" in r for r in v.reasons)
    v2 = m.valuate(st, tal, "no-such-village", 1.0, False)
    assert v2.grade == "ABSTAIN" and v2.p10 is None


def test_grade_boundaries():
    r = GRADE_RULES
    assert assign_grade(10, 1.8) == "A"
    assert assign_grade(10, 1.81) == "B"
    assert assign_grade(9, 1.2) == "B"
    assert assign_grade(5, 2.0) == "B"
    assert assign_grade(5, 2.01) == "C"
    assert assign_grade(12, 2.5) == "C"
    assert assign_grade(12, 2.51) == "ABSTAIN"
    assert assign_grade(4, 1.1) == "ABSTAIN"
    assert r["min_comps"] == 5 and r["a_min_comps"] == 10


def test_wide_band_abstains(data):
    g, c = data
    m = ValuationModel(g, c, rules={"abstain_ratio": 1.01})
    st, tal, vil = _rich_village(data, m)
    v = m.valuate(st, tal, vil, 1.0, False)
    assert v.grade == "ABSTAIN" and any("P90/P10" in r for r in v.reasons)


def test_time_adjustment_capped(data):
    g, c = data
    m = ValuationModel(g, c)
    assert m.g_raw > 0
    capped = ValuationModel(g.assign(annual_revision=0.0), c)
    assert (capped._growth(np.arange(len(capped.y))) == 0).all()
    assert (m._growth(np.arange(len(m.y))) <= m.rev + 1e-12).all()


def test_coverage_near_nominal_lovo():
    g, c = generate(seed=3, n_comps=1800)
    r = lovo(g, c, min_comps=8)
    # tuned to be conservative: P10 breached no more than ~nominal, coverage not collapsed
    assert r["p10_breach_rate"] < 0.15
    assert 0.65 < r["coverage_p10_p90"] < 0.90
    # lender-facing P10 beats guidance alone on breach rate? Guidance is breached far more often.
    assert r["p10_breach_rate"] < r["baseline_same_subset"]["p10_breach_rate"]


def test_temporal_backtest_deterministic_and_calibrated():
    g, c = generate(seed=4, n_comps=1800)
    a, b = temporal(g, c), temporal(g, c)
    assert a == b
    assert a["p10_breach_rate"] < 0.12 and 0.65 < a["coverage_p10_p90"] < 0.90


def test_overestimate_beats_guidance_baseline_temporal():
    """Session 13 acceptance: valuations must not harm borrowers (P50 and lender value)."""
    for seed in (4, 6):
        g, c = generate(seed=seed, n_comps=1800)
        a = temporal(g, c)
        base = a["baseline_same_subset"]["overestimate_rate"]
        assert a["overestimate_rate"] < base
        assert a["lender_overestimate_rate"] < base


def test_hard_floor_makes_p50_overestimate_at_least_baseline():
    """Structural: with P50>=guidance, P50 overestimates whenever guidance does."""
    g, c = generate(seed=4, n_comps=1800)
    a = temporal(g, c, rules=dict(hard_floor=True))
    assert a["overestimate_rate"] >= a["baseline_same_subset"]["overestimate_rate"] - 1e-9


def test_p90_cap_and_ordering(data):
    g, c = data
    m = ValuationModel(g, c)
    r = g.iloc[0]
    v = m.valuate(r.state, r.taluka, r.village, 1.0, False)
    if v.grade != "ABSTAIN":
        assert v.p10 <= v.p50 <= v.p90 <= m.rules["p90_cap"] * v.p50 + 1e-6

