import pandas as pd
import pytest
from hissa_value.loaders import normalise_guidance, normalise_comps, merge_raw
from hissa_value import load_guidance, load_comps


def test_guidance_acre_to_ha_and_class():
    raw = pd.DataFrame({"Village Name": ["A", "A", "B"], "Land Type": ["Irrigated (Bagayat)", "Jirayat", "Jirayat"],
                        "Rate": ["4,04,686", "2,02,343", "100000"]})
    g = normalise_guidance(raw, "KA", "Kalaburagi", "acre", "2025-04-01", 0.05)
    a = g[(g.village == "a") & (g.land_class == "irrigated")].iloc[0]
    assert a.rate_per_ha == pytest.approx(1_000_000, rel=1e-3)
    assert set(g.land_class) == {"irrigated", "dry"} and g.state.iloc[0] == "ka"


def test_comps_drop_bad_rows_never_impute():
    raw = pd.DataFrame({"village": ["a", "a", "a", "a"], "survey_no": ["1", "2", "3", "4"],
                        "registration_date": ["01/02/2023", "bad", "05/03/2023", "07/03/2023"],
                        "area": [2.0, 1.0, None, 1.0], "consideration_amount": ["8,00,000", "5", "5", "0"]})
    c = normalise_comps(raw, "MH", "South Solapur", "acre")
    assert len(c) == 1
    r = c.iloc[0]
    assert r.area_ha == pytest.approx(2 * 0.404686) and r.date == pd.Timestamp("2023-02-01")
    assert r.market_value_stamp == r.consideration


def test_missing_columns_raise():
    with pytest.raises(ValueError):
        normalise_comps(pd.DataFrame({"village": ["a"]}), "mh", "x", "ha")


def test_merge_raw(tmp_path):
    g = normalise_guidance(pd.DataFrame({"village": ["a"], "rate": [5e5]}), "mh", "t", "ha", "2025-01-01", 0.05)
    g.to_csv(tmp_path / "guidance.mh-t.csv", index=False)
    assert merge_raw(tmp_path) == (1, 0)
    assert len(load_guidance(tmp_path / "guidance.csv")) == 1
