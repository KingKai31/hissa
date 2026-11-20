"""Stall-code accuracy: the stored labelled set, plus a larger freshly generated set."""
from __future__ import annotations

import random

from . import paths
from .stats import prop

SYN = "synthetic"


def run(n_generated: int = 600) -> list[dict]:
    from hissa_case.generator import FEATURES, generate_case
    from hissa_case.scoring import load_cases
    from hissa_case.stall import CODES, triage
    from hissa_rules.models import State

    out = []
    # (a) stored labelled set (casework/eval/cases)
    cases = load_cases()
    exact = sum(set(triage(c["_input"]).code_names) == set(c["expected_codes"]) for c in cases)
    route = sum(triage(c["_input"]).route.value == c["expected_route"] for c in cases)
    human = sum(c.get("human_codes") is not None for c in cases)
    out.append(prop("stall.stored_exact", "Stall-code set exactly right (stored labelled set)", "stall codes", SYN,
                    exact, len(cases),
                    note=f"casework/eval/cases. Labels are written by construction of the synthetic generator, "
                         f"not by people: {human} of {len(cases)} have a human label, so inter-rater kappa is NOT measured."))
    out.append(prop("stall.stored_route", "Route (FREE_CAMP / HISSA_CASE / DLSA) correct (stored set)", "stall codes",
                    SYN, route, len(cases), note="Same cases and caveat."))

    # (b) fresh larger set: random feature mixes, both states, both scripts; seeds disjoint from the stored set
    rng = random.Random(16)
    exact = route = 0
    lab_ok = lab_n = 0
    per = {k: [0, 0] for k in CODES}
    for i in range(n_generated):
        feats = tuple(f for f in FEATURES if rng.random() < 0.2)
        st = rng.choice([State.MH, State.KA])
        g = generate_case(1_000_000 + i, st, feats, script=rng.choice(["latin", "native"]))
        t = triage(g.input)
        got, exp = set(t.code_names), set(g.expected_codes)
        exact += got == exp
        route += t.route.value == g.expected_route
        for k in CODES:
            lab_n += 1
            lab_ok += (k in got) == (k in exp)
            per[k][0] += (k in got) == (k in exp)
            per[k][1] += 1
    out.append(prop("stall.gen_exact", "Stall-code set exactly right (generated set)", "stall codes", SYN, exact,
                    n_generated, note="Fresh seeds 1,000,000+; 10 features each on w.p. 0.2; labels by construction."))
    out.append(prop("stall.gen_label", "Per-code decisions correct (generated set)", "stall codes", SYN, lab_ok,
                    lab_n, note=f"{len(CODES)} codes x {n_generated} cases. Per-code: "
                                + ", ".join(f"{k} {v[0]}/{v[1]}" for k, v in per.items())))
    out.append(prop("stall.gen_route", "Route correct (generated set)", "stall codes", SYN, route, n_generated))
    return out
