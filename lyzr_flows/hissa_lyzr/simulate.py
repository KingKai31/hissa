"""Nudge simulation: agent-style policy vs fixed schedule on a synthetic cohort (hissa_case generator).

RESPONSE MODEL (assumed, NOT measured; shows the mechanism, not real-world effect size):
 - Each heir has a hidden preferred channel and preferred window. Female: sakhi 60% / in_person 40%.
   Migrated male: whatsapp 70% / sms 30%. Other male: sms 50% / in_person 30% / ivr_call 20%.
   Window: morning (08-12) or evening (17-21), 50/50.
 - P(consent | k-th nudge) = min(0.8, 0.05 * 3.0[channel == preferred] * 1.6[hour in window] * 0.85**k).
 - A heir who consents is not nudged again. Horizon 14 days. Both arms pass through the same
   deterministic constraints, and use common random numbers per (heir, nudge index).
POLICY proposer (stands in for the Reach agent offline): sees only gender/migrated/#nudges.
 female -> sakhi 11:00; migrated -> whatsapp 19:00; other -> sms 10:00, then in_person after 2 misses.
FIXED: sms at 12:00 every day (constraints then thin it to every 3 days; females are forced to sakhi)."""
import random
from dataclasses import dataclass
from datetime import datetime, timedelta

from hissa_case.generator import FEATURES, generate_case
from hissa_rules.models import State

from .policy import HeirState, apply_constraints
from .schemas import Channel, NudgeProposal

HORIZON_DAYS = 14
START = datetime(2026, 1, 5, 8, 0)


@dataclass(frozen=True)
class SimHeir:
    id: str
    gender: str
    migrated: bool


def cohort(n_families: int = 150, seed: int = 0) -> list[SimHeir]:
    rng = random.Random(seed)
    heirs = []
    for i in range(n_families):
        feats = tuple(f for f in FEATURES if rng.random() < 0.2)
        st = rng.choice([State.MH, State.KA])
        g = generate_case(seed * 100003 + i, st, feats, script="latin")
        for m in g.input.family.members:
            if m.alive and not m.is_minor and m.relation != "deceased":
                heirs.append(SimHeir(f"{g.input.id}:{m.id}", m.gender.value, bool(m.migrated)))
    return heirs


def _latent(h: SimHeir, seed: int) -> tuple[Channel, str]:
    r = random.Random(f"latent:{seed}:{h.id}")
    if h.gender == "F":
        pc = Channel.SAKHI if r.random() < 0.6 else Channel.IN_PERSON
    elif h.migrated:
        pc = Channel.WHATSAPP if r.random() < 0.7 else Channel.SMS
    else:
        u = r.random()
        pc = Channel.SMS if u < 0.5 else (Channel.IN_PERSON if u < 0.8 else Channel.IVR_CALL)
    return pc, ("morning" if r.random() < 0.5 else "evening")


def _in_window(hour: int, w: str) -> bool:
    return 8 <= hour < 12 if w == "morning" else 17 <= hour < 21


def p_consent(ch: Channel, hour: int, pc: Channel, w: str, k: int) -> float:
    return min(0.8, 0.05 * (3.0 if ch == pc else 1.0) * (1.6 if _in_window(hour, w) else 1.0) * 0.85 ** k)


def propose_policy(h: SimHeir, day: datetime, k: int) -> NudgeProposal:
    if h.gender == "F":
        ch, hr = Channel.SAKHI, 11
    elif h.migrated:
        ch, hr = Channel.WHATSAPP, 19
    else:
        ch, hr = (Channel.IN_PERSON, 10) if k >= 2 else (Channel.SMS, 10)
    return NudgeProposal(heir_id=h.id, when=day.replace(hour=hr, minute=0), channel=ch)


def propose_fixed(h: SimHeir, day: datetime, k: int) -> NudgeProposal:
    return NudgeProposal(heir_id=h.id, when=day.replace(hour=12, minute=0), channel=Channel.SMS)


def run_arm(heirs: list[SimHeir], proposer, seed: int = 0) -> dict[str, bool]:
    out = {}
    for h in heirs:
        pc, w = _latent(h, seed)
        last, k, ok = None, 0, False
        for d in range(HORIZON_DAYS):
            day = START + timedelta(days=d)
            plan = apply_constraints(proposer(h, day, k), HeirState(h.id, h.gender, False, last), day)
            if plan.when.date() != day.date():
                continue
            u = random.Random(f"u:{seed}:{h.id}:{k}").random()
            last, k = plan.when, k + 1
            if u < p_consent(plan.channel, plan.when.hour, pc, w, k - 1):
                ok = True
                break
        out[h.id] = ok
    return out


def simulate(n_families: int = 150, seed: int = 0, boots: int = 2000) -> dict:
    heirs = cohort(n_families, seed)
    pol, fix = run_arm(heirs, propose_policy, seed), run_arm(heirs, propose_fixed, seed)
    d = [int(pol[h.id]) - int(fix[h.id]) for h in heirs]
    n = len(d)
    r = random.Random(f"boot:{seed}")
    means = sorted(sum(d[r.randrange(n)] for _ in range(n)) / n for _ in range(boots))
    return {"n_heirs": n, "policy_rate": sum(pol.values()) / n, "fixed_rate": sum(fix.values()) / n,
            "lift": sum(d) / n, "ci95": (means[int(0.025 * boots)], means[int(0.975 * boots) - 1])}


if __name__ == "__main__":
    import json
    print(json.dumps(simulate(), indent=2))
