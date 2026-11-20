"""End-to-end demo timing: in-process pipeline on synthetic data, repeated. No network, no database.

Stages: sign+parse+verify a 7/12 -> heir graph + stall triage + succession -> valuation band -> lendability card PDF.
The HTTP+Postgres demo (scripts/demo_seed.py, ~10 s per S12) is NOT re-measured here: it needs the dev DB."""
from __future__ import annotations

import statistics
import time

from . import paths
from .stats import bootstrap_ci, scalar

SYN = "synthetic"


def run(reps: int = 20) -> tuple[list[dict], dict]:
    from hissa_case.generator import generate_case
    from hissa_case.stall import triage
    from hissa_intake import parse_mh, verify_detailed
    from hissa_packets import LendabilityCard, LendabilityInput, build_card, card_pdf
    from hissa_rules.models import State
    from hissa_value import ValuationModel
    from hissa_value.synth import generate
    from synth_doc import make_signed_712

    g, c = generate(0)
    t0 = time.perf_counter()
    model = ValuationModel(g, c)
    fit_s = time.perf_counter() - t0
    row = c[c["state"].str.lower() == "mh"].iloc[0]

    stages: dict[str, list[float]] = {k: [] for k in ("intake", "succession", "valuation", "card_pdf", "total")}
    for i in range(reps):
        T = time.perf_counter()
        pdf, root = make_signed_712("Solapur", "Akkalkot", "Hannur", "118", "2", "1.80.00", ["Shivaji Patil"])
        rec = parse_mh.parse_pdf(pdf, [root])
        ver = verify_detailed(rec)
        t1 = time.perf_counter()
        gen = generate_case(i, State.MH, ("migrant",) if i % 2 else (), script="latin")
        tri = triage(gen.input)
        t2 = time.perf_counter()
        v = model.valuate(row.state, row.taluka, row.village, float(row.area_ha), True, row.date)
        t3 = time.perf_counter()
        inp = LendabilityInput(case_id=f"demo-{i:03d}", parcel_id=f"parcel-{i:03d}", state="MH", mutation="RECORDED",
                               succession=tri.rules_status or "UNDETERMINED", heirs_documented=True,
                               value={"grade": v.grade, "p10": v.lender_value})
        card_pdf(build_card(inp))
        t4 = time.perf_counter()
        for k, d in zip(stages, (t1 - T, t2 - t1, t3 - t2, t4 - t3, t4 - T)):
            stages[k].append(d)
    out = []
    for k, xs in stages.items():
        med = statistics.median(xs)
        out.append(scalar(f"e2e.{k}", f"{'Total pipeline' if k == 'total' else 'Stage: ' + k} - median seconds", "end-to-end demo",
                          SYN, med, bootstrap_ci(xs), reps, "seconds", "bootstrap of median (2000)",
                          note=f"{reps} runs, in-process, one Windows laptop, warm model. min {min(xs):.2f}s max {max(xs):.2f}s."
                               + (f" One-off valuation model fit (not in total): {fit_s:.1f}s." if k == "total" else "")))
    return out, {"fit_s": fit_s, "stages": stages, "verify_status": str(ver.status), "triage_status": str(tri.rules_status)}
