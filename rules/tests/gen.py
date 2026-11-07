"""Seeded random generator of valid (synthetic) family cases, for property tests."""
import random
from datetime import date, timedelta

from hissa_rules.models import FamilyCase

M, F = "M", "F"


def random_case(seed: int) -> FamilyCase:
    r = random.Random(seed * 2654435761 + 12345)
    D0 = date(2000, 1, 1) + timedelta(days=r.randrange(0, 25 * 365))
    persons: dict[str, dict] = {}
    n = [0]

    def status():
        x = r.random()
        return "alive" if x < 0.55 else ("before" if x < 0.8 else "after")

    def mk(gender, st=None, parents=(), spouses=()):
        n[0] += 1
        pid = f"p{n[0]}"
        st = st or status()
        d = {"id": pid, "gender": gender, "parent_ids": list(parents), "spouse_ids": list(spouses)}
        if st == "alive":
            d.update(alive=True, is_minor=r.random() < 0.15)
        elif st == "before":
            d.update(alive=False, death_date=D0 - timedelta(days=r.randrange(1, 9000)))
        else:
            d.update(alive=False, death_date=D0 + timedelta(days=r.randrange(1, 5000)))
        if r.random() < 0.1:
            d["remarried"] = True
        if r.random() < 0.01:
            d["personal_law"] = "MUSLIM"
        persons[pid] = d
        return pid

    og = r.choice([M, F])
    owner = {"id": "owner", "gender": og, "death_date": D0,
             "personal_law": "HINDU" if r.random() < 0.97 else r.choice(["MUSLIM", "CHRISTIAN", "PARSI", "OTHER"]),
             "parent_ids": [], "spouse_ids": []}
    spouses = []
    for _ in range(r.choice([0, 1, 1, 2]) if og == M else r.choice([0, 1])):
        spouses.append(mk(F if og == M else M, spouses=["owner"]))

    def add_parents(pid, st_p=None):
        """Create father/mother for pid; returns ids."""
        ids = []
        for g in (M, F):
            if r.random() < 0.6:
                ids.append(mk(g))
        if len(ids) == 2:
            persons[ids[0]]["spouse_ids"].append(ids[1])
        for i in ids:
            (owner if pid == "owner" else persons[pid])["parent_ids"].append(i)
        return ids

    ps = add_parents("owner")
    for x in ps:  # grandparents
        if r.random() < 0.3:
            add_parents(x)
    for sp in spouses:  # husband/wife's own parents (heirs of husband etc.)
        if r.random() < 0.5:
            add_parents(sp)

    def add_children(parent, other, depth):
        k = r.choice([0, 1, 2, 2, 3]) if depth == 1 else r.choice([0, 0, 1, 2])
        for _ in range(k):
            g = r.choice([M, F])
            c = mk(g, parents=[parent] + ([other] if other else []))
            if r.random() < 0.4 and persons[c].get("alive") is not None:
                mk(F if g == M else M, spouses=[c])
            if depth < 3 and (r.random() < 0.5):
                sp = next((s for s in persons.values() if c in s["spouse_ids"]), None)
                add_children(c, sp["id"] if sp and r.random() < 0.7 else None, depth + 1)

    add_children("owner", r.choice(spouses) if spouses and r.random() < 0.8 else None, 1)

    # siblings of the owner (+ their spouses and children)
    for _ in range(r.choice([0, 0, 1, 2, 3])):
        if ps and r.random() < 0.9:
            sib_parents = ps if r.random() < 0.7 else [r.choice(ps)]
            s = mk(r.choice([M, F]), parents=sib_parents)
            if persons[s]["gender"] == M and r.random() < 0.4:
                mk(F, spouses=[s])
            add_children(s, None, 2)

    pt = r.choices(["separate", "unknown", "coparcenary"], [0.55, 0.2, 0.25])[0]
    if og == F and pt == "coparcenary" and r.random() < 0.9:
        pt = "separate"
    flags = {}
    for k in ("will_exists", "prior_release", "dispute", "tenure_restricted"):
        if r.random() < 0.02:
            flags[k] = True
    if r.random() < 0.03:
        flags["prior_partition"] = {"date": date(1995, 1, 1) + timedelta(days=r.randrange(0, 5000)),
                                    "registered_deed_or_decree": r.random() < 0.5}
    return FamilyCase.model_validate({
        "state": r.choice(["MH", "KA"]), "deceased": owner, "property_type": pt,
        "property_source": r.choice(["father", "mother", "husband", "father_in_law", "other", "unknown"]),
        "persons": list(persons.values()), "flags": flags})


def shuffled(case: FamilyCase, seed: int) -> FamilyCase:
    r = random.Random(seed)
    d = case.model_dump()
    r.shuffle(d["persons"])
    for p in d["persons"] + [d["deceased"]]:
        for k in ("parent_ids", "child_ids", "spouse_ids"):
            r.shuffle(p[k])
    return FamilyCase.model_validate(d)
