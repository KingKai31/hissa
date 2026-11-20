"""Agent-nudge simulation: policy-style proposer vs fixed schedule, plus constraint compliance."""
from __future__ import annotations

import random
from datetime import datetime, timedelta

from . import paths
from .stats import prop, scalar

SYN = "synthetic"


def run(n_families: int = 300, seed: int = 0, boots: int = 2000) -> list[dict]:
    from hissa_lyzr.simulate import (HORIZON_DAYS, START, cohort, propose_fixed, propose_policy, run_arm)

    heirs = cohort(n_families, seed)
    pol, fix = run_arm(heirs, propose_policy, seed), run_arm(heirs, propose_fixed, seed)
    n = len(heirs)
    kp, kf = sum(pol.values()), sum(fix.values())
    d = [int(pol[h.id]) - int(fix[h.id]) for h in heirs]
    r = random.Random(f"boot:{seed}")
    means = sorted(sum(d[r.randrange(n)] for _ in range(n)) / n for _ in range(boots))
    ci = (means[int(0.025 * boots)], means[int(0.975 * boots) - 1])
    caveat = ("SIMULATION under an ASSUMED response model (hidden preferred channel/time per heir; documented in "
              "hissa_lyzr/simulate.py). It shows the mechanism of matching channel/time, NOT a measured real-world "
              "effect. No real heir has been nudged.")
    out = [
        prop("nudge.policy_rate", f"Heirs consenting within {HORIZON_DAYS} d, agent-style policy", "agent nudges", SYN,
             kp, n, note=caveat),
        prop("nudge.fixed_rate", f"Heirs consenting within {HORIZON_DAYS} d, fixed SMS schedule", "agent nudges", SYN,
             kf, n, note="Same heirs, same random draws, same constraints."),
        scalar("nudge.lift", "Consent lift, policy minus fixed (paired)", "agent nudges", SYN, sum(d) / n, ci, n,
               "percentage points (as fraction)", "paired bootstrap (2000)", note=caveat, good="high"),
    ]

    # compliance: random (adversarial) proposals must always come out compliant after the constraints
    from hissa_lyzr.policy import FEMALE_OK, HeirState, MIN_GAP, apply_constraints
    from hissa_lyzr.schemas import Channel, NudgeProposal
    rr = random.Random(16)
    now = datetime(2026, 3, 2, 9, 0)
    N, ok = 5000, 0
    for _ in range(N):
        g = rr.choice("MF")
        last = None if rr.random() < 0.4 else now - timedelta(hours=rr.randrange(0, 200))
        ch = rr.choice(list(Channel))
        when = now + timedelta(minutes=rr.randrange(-600, 6000))
        consent = rr.random() < 0.3
        plan = apply_constraints(NudgeProposal(heir_id="h", when=when, channel=ch), HeirState("h", g, consent, last), now)
        good = plan.when >= now and 8 <= plan.when.hour < 21
        good &= not (g == "F" and plan.channel not in FEMALE_OK)
        good &= not (plan.channel == Channel.IVR_CALL and not consent)
        good &= last is None or plan.when >= last + MIN_GAP
        ok += good
    out.append(prop("nudge.compliance", "Random adversarial nudge proposals that end compliant", "agent nudges", SYN, ok, N,
                    note="Rules checked independently: quiet hours 21-08, female heirs sakhi/in-person only, no cold "
                         "calls, >=72 h between nudges, never in the past."))
    return out
