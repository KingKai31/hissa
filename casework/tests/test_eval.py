from hissa_case.scoring import CASES_DIR, kappa, load_cases, score


def test_35_cases_and_labels_columns():
    cases = load_cases()
    assert len(cases) == 35 == len(list(CASES_DIR.glob("*.yaml")))
    assert all("human_codes" in c for c in cases)


def test_eval_accuracy_perfect_on_synthetic():
    r = score(load_cases())
    assert r["set_exact_accuracy"] == r["label_accuracy"] == r["route_accuracy"] == 1.0
    assert r["human_labelled"] == 0 and "kappa_system_vs_human" not in r


def test_every_code_and_route_covered_in_eval():
    cases = load_cases()
    seen = {k for c in cases for k in c["expected_codes"]}
    assert len(seen) == 7
    assert {c["expected_route"] for c in cases} == {"FREE_CAMP", "HISSA_CASE", "DLSA"}


def test_kappa():
    assert kappa([True, False, True, False], [True, False, True, False]) == 1.0
    assert kappa([True, True, False, False], [True, False, True, False]) == 0.0
    assert kappa([True, False, True, False], [False, True, False, True]) == -1.0
    assert kappa([], []) is None


def test_score_with_human_labels():
    cases = load_cases()
    for c in cases:
        c["human_codes"] = list(c["expected_codes"])
    r = score(cases)
    assert r["human_labelled"] == 35 and r["kappa_system_vs_human"] == 1.0
    cases[0]["human_codes"] = ["tenure_flag"]
    assert score(cases)["kappa_system_vs_human"] < 1.0
