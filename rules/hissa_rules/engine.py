"""Pure, deterministic Hindu succession engine. No LLM, no I/O (rule tables are read once from disk)."""
from collections import defaultdict
from datetime import date
from fractions import Fraction

from .graph import build_graph
from .models import (Assumption, FamilyCase, Gender, HeirShare, PersonalLaw, PropertySource, PropertyType,
                     Status, SuccessionResult, TrailHeir, TrailStep)
from .tables import load_tables

ONE = Fraction(1)
M, F = Gender.M, Gender.F
ROUTE = "DLSA/advocate"
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX"]

REASONS = {
    "PERSONAL_LAW_NOT_SUPPORTED": "The owner's personal law is not Hindu (Hindu, Buddhist, Jain, Sikh); only the Hindu Succession Act is supported.",
    "DEATH_BEFORE_HSA_1956": "The owner died before the Hindu Succession Act, 1956 came into force.",
    "PRE_2005_COPARCENARY": "Coparcenary property of an owner who died before 9-9-2005 follows the older law, which is not supported.",
    "COPARCENARY_FEMALE_OWNER": "Coparcenary property of a deceased female owner is not supported.",
    "WILL_EXISTS": "A will exists; testamentary succession is not supported.",
    "PRIOR_RELEASE": "A release deed or relinquishment exists.",
    "DISPUTE": "The property or succession is disputed.",
    "TENURE_RESTRICTED": "The land tenure restricts succession or transfer.",
    "PRIOR_PARTITION_REGISTERED_BEFORE_2004_12_20": "A partition by registered deed or decree before 20-12-2004 exists and may defeat a daughter's coparcenary share.",
    "PRIOR_PARTITION_NOT_QUALIFYING": "A partition is reported but it is not a registered deed or decree dated before 20-12-2004; its effect needs legal review.",
    "SOURCE_OF_PROPERTY_UNKNOWN": "A female owner left no children or husband and the source of her property is unknown (needed for s.15(2)).",
    "BEYOND_CLASS_II": "No Class I or Class II heir was identified; agnates and cognates are not supported.",
    "SIMULTANEOUS_DEATH": "Two relevant persons died on the same date; who survived whom is uncertain.",
    "NON_HINDU_HEIR": "An heir is not Hindu; personal law of the heir is not supported.",
    "DESCENDANT_BEYOND_CLASS_I": "A descendant more than three generations down is involved, beyond the Class I list.",
    "WIDOW_OUTSIDE_CLASS_I_LIST": "A widow of a predeceased male descendant who is not listed as a Class I heir is involved.",
    "DESCENDANT_BEYOND_S15_1_A": "A descendant beyond children of a predeceased child of a female owner is involved.",
    "MULTIPLE_HUSBANDS": "More than one husband must be considered for a female owner.",
    "HUSBAND_NOT_IDENTIFIED": "The husband whose heirs must be found is not identified.",
    "FATHER_NOT_IDENTIFIED": "The father whose heirs must be found is not identified.",
    "S15_2_FATHER_ALIVE": "The property came from the father who is still alive, so his heirs cannot be fixed.",
    "HALF_BLOOD_PREFERENCE_NOT_SUPPORTED": "Full-blood and half-blood relatives compete in the same entry (s.18); not supported.",
    "RULE_NOT_IN_FORCE": "A required rule was not in force on the relevant date.",
}


class Undetermined(Exception):
    def __init__(self, *codes):
        super().__init__(",".join(codes))
        self.codes = tuple(codes)


class _Engine:
    def __init__(self, case: FamilyCase):
        self.case = case
        self.g = build_graph(case)
        self.p = self.g.people
        self.owner = case.deceased.id
        self.D0 = case.deceased.death_date
        self.T = load_tables()
        self.cur = frozenset()
        self.trail: list[TrailStep] = []
        self.final: dict[str, Fraction] = defaultdict(Fraction)
        self.contrib: dict[str, set] = defaultdict(set)
        self.rules_used: set = set()

    # ---- helpers -------------------------------------------------
    def alive_at(self, pid, D):
        if pid in self.cur:
            return False
        q = self.p[pid]
        if q.alive or q.death_date > D:
            return True
        if q.death_date == D:
            raise Undetermined("SIMULTANEOUS_DEATH")
        return False

    def in_force(self, rid, D):
        if not self.T[rid].in_force(D):
            raise Undetermined("RULE_NOT_IN_FORCE")
        self.rules_used.add(rid)

    def _has_alive_desc(self, x, D):
        return any(self.alive_at(k, D) or self._has_alive_desc(k, D) for k in sorted(self.g.children[x]))

    def _parents_g(self, x, gender):
        return [y for y in sorted(self.g.parents[x]) if self.p[y].gender == gender]

    # ---- Class I (s.8 / s.10) ------------------------------------
    def _child_unit(self, c, D, depth, agn):
        """Returns (kind, [(pid, fraction, rules)]) for child c at `depth` below the intestate."""
        if self.alive_at(c, D):
            if depth > 3:
                raise Undetermined("DESCENDANT_BEYOND_CLASS_I")
            return "single", [(c, ONE, ())]
        subs = []
        if self.p[c].gender == M:
            ws = []
            for s in sorted(self.g.spouses[c]):
                if self.alive_at(s, D):
                    if self.p[s].remarried and self.T["HSA_S24"].in_force(D):
                        self.rules_used.add("HSA_S24")
                        continue
                    ws.append(s)
            if ws:
                if not (agn and depth <= 2):
                    raise Undetermined("WIDOW_OUTSIDE_CLASS_I_LIST")
                subs.append([(w, ONE / len(ws), ()) for w in ws])
        for k in sorted(self.g.children[c]):
            kind, items = self._child_unit(k, D, depth + 1, agn and self.p[k].gender == M)
            if items:
                subs.append(items)
        if not subs:
            return "branch", []
        m = len(subs)
        return "branch", [(pid, f / m, r + ("HSA_S10_R4",)) for u in subs for pid, f, r in u]

    def _class_i(self, dec, D):
        units = []
        ws = [s for s in sorted(self.g.spouses[dec]) if self.alive_at(s, D)]
        if ws:
            units.append([(w, ONE / len(ws), ("HSA_S10_R1",)) for w in ws])
        for c in sorted(self.g.children[dec]):
            kind, items = self._child_unit(c, D, 1, self.p[c].gender == M)
            if items:
                tag = "HSA_S10_R2" if kind == "single" else "HSA_S10_R3"
                units.append([(pid, f, r + (tag,)) for pid, f, r in items])
        for mo in self._parents_g(dec, F):
            if self.alive_at(mo, D):
                units.append([(mo, ONE, ("HSA_S10_R2",))])
        n = len(units)
        return [(pid, f / n, r + ("HSA_S8_CLASS_I",)) for u in units for pid, f, r in u] if n else []

    # ---- Class II (s.8 Schedule) ---------------------------------
    def _sibs(self, x):
        px = self.g.parents[x]
        cand = set()
        for par in px:
            cand |= self.g.children[par]
        cand.discard(x)
        return [(y, "full" if self.g.parents[y] == px else "half") for y in sorted(cand)]

    def _path(self, x, genders):
        cur = [x]
        for gen in genders:
            cur = [k for y in cur for k in sorted(self.g.children[y]) if self.p[k].gender.value == gen]
        return [(k, None) for k in cur]

    def _class_ii(self, dec, D):
        g = self.g
        fathers = self._parents_g(dec, M)
        mothers = self._parents_g(dec, F)
        sibs = self._sibs(dec)
        brothers_widows = []
        for b, _ in sibs:
            if self.p[b].gender == M and not self.alive_at(b, D):
                for s in sorted(g.spouses[b]):
                    if self.p[s].remarried and self.T["HSA_S24"].in_force(D):
                        if self.alive_at(s, D):
                            self.rules_used.add("HSA_S24")
                        continue
                    brothers_widows.append((s, None))
        fathers_widows = [(s, None) for f in fathers if not self.alive_at(f, D)
                          for s in sorted(g.spouses[f]) if s not in g.parents[dec]]
        entries = [
            [(f, None) for f in fathers],
            self._path(dec, "MFM") + self._path(dec, "MFF") + [(y, b) for y, b in sibs if self.p[y].gender == M]
            + [(y, b) for y, b in sibs if self.p[y].gender == F],
            self._path(dec, "FMM") + self._path(dec, "FMF") + self._path(dec, "FFM") + self._path(dec, "FFF"),
            [(k, b) for y, b in sibs for k in sorted(g.children[y])],
            [(x, None) for f in fathers for x in sorted(g.parents[f])],
            fathers_widows + brothers_widows,
            [e for f in fathers for e in self._sibs(f)],
            [(x, None) for m in mothers for x in sorted(g.parents[m])],
            [e for m in mothers for e in self._sibs(m)],
        ]
        for roman, items in zip(ROMAN, entries):
            seen, live = set(), []
            for pid, b in items:
                if pid not in seen and self.alive_at(pid, D):
                    seen.add(pid)
                    live.append((pid, b))
            if live:
                if {"full", "half"} <= {b for _, b in live if b}:
                    raise Undetermined("HALF_BLOOD_PREFERENCE_NOT_SUPPORTED")
                n = len(live)
                return [(pid, ONE / n, ("HSA_S8_CLASS_II", "HSA_SCH_CL2_" + roman)) for pid, _ in live]
        return []

    def _devolve_male(self, dec, D):
        r = self._class_i(dec, D) or self._class_ii(dec, D)
        if not r:
            raise Undetermined("BEYOND_CLASS_II")
        return r

    # ---- Female intestate (s.15 / s.16) ---------------------------
    def _category(self, dec, kind, source, top):
        if kind == "partition":
            return "OTHER"  # coparcenary right acquired by birth, not "inherited" (flagged assumption)
        if top:
            return {PropertySource.FATHER: "PARENT", PropertySource.MOTHER: "PARENT",
                    PropertySource.HUSBAND: "HUSBAND", PropertySource.FATHER_IN_LAW: "HUSBAND",
                    PropertySource.OTHER: "OTHER", PropertySource.UNKNOWN: "UNKNOWN"}[self.case.property_source]
        if source in self.g.parents[dec]:
            return "PARENT"
        if source in self.g.spouses[dec] or any(source in self.g.parents[s] for s in self.g.spouses[dec]):
            return "HUSBAND"
        return "OTHER"

    def _heirs_of(self, person, D, tags):
        return [(pid, f, r + tags) for pid, f, r in self._devolve_male(person, D)]

    def _devolve_female(self, dec, D, cat):
        units = []
        hs = [s for s in sorted(self.g.spouses[dec]) if self.alive_at(s, D)]
        if len(hs) > 1:
            raise Undetermined("MULTIPLE_HUSBANDS")
        if hs:
            units.append([(hs[0], ONE, ("HSA_S15_1_A",))])
        for c in sorted(self.g.children[dec]):
            if self.alive_at(c, D):
                units.append([(c, ONE, ("HSA_S15_1_A",))])
                continue
            gk = []
            for k in sorted(self.g.children[c]):
                if self.alive_at(k, D):
                    gk.append(k)
                elif self._has_alive_desc(k, D):
                    raise Undetermined("DESCENDANT_BEYOND_S15_1_A")
            if gk:
                units.append([(k, ONE / len(gk), ("HSA_S15_1_A", "HSA_S16_R2")) for k in gk])
        if units:
            n = len(units)
            return [(pid, f / n, r + ("HSA_S16_R1",)) for u in units for pid, f, r in u]
        # no husband alive and no children/grandchildren by representation
        if cat == "UNKNOWN":
            raise Undetermined("SOURCE_OF_PROPERTY_UNKNOWN")
        fathers = self._parents_g(dec, M)
        husbands = sorted(self.g.spouses[dec])
        if cat == "PARENT":
            if len(fathers) != 1:
                raise Undetermined("FATHER_NOT_IDENTIFIED")
            if self.alive_at(fathers[0], D):
                raise Undetermined("S15_2_FATHER_ALIVE")
            return self._heirs_of(fathers[0], D, ("HSA_S15_2_A", "HSA_S16_R3"))
        if cat == "HUSBAND":
            if len(husbands) != 1:
                raise Undetermined("HUSBAND_NOT_IDENTIFIED")
            return self._heirs_of(husbands[0], D, ("HSA_S15_2_B", "HSA_S16_R3"))
        # OTHER: s.15(1)(b) .. (d)
        if husbands:
            if len(husbands) != 1:
                raise Undetermined("MULTIPLE_HUSBANDS")
            return self._heirs_of(husbands[0], D, ("HSA_S15_1_B", "HSA_S16_R1"))
        parents = [x for x in sorted(self.g.parents[dec]) if self.alive_at(x, D)]
        if parents:
            return [(x, ONE / len(parents), ("HSA_S15_1_C", "HSA_S16_R1")) for x in parents]
        if len(fathers) != 1:
            raise Undetermined("FATHER_NOT_IDENTIFIED")
        return self._heirs_of(fathers[0], D, ("HSA_S15_1_D", "HSA_S16_R1"))

    # ---- Coparcenary (s.6, post-2005) ------------------------------
    def _rep(self, c, D, depth):
        subs = []
        for k in sorted(self.g.children[c]):
            if self.alive_at(k, D):
                if depth + 1 > 3:
                    raise Undetermined("DESCENDANT_BEYOND_CLASS_I")
                subs.append([(k, ONE)])
            else:
                u = self._rep(k, D, depth + 1)
                if u:
                    subs.append(u)
        return [(pid, f / len(subs)) for u in subs for pid, f in u]

    def _coparcenary_items(self, D):
        slots = []
        for c in sorted(self.g.children[self.owner]):
            if self.alive_at(c, D):
                slots.append([(c, ONE)])
            else:
                u = self._rep(c, D, 1)
                if u:
                    slots.append(u)
        w = ONE / (len(slots) + 1)
        tags = ("HSA_S6_2005", "HSA_S6_NOTIONAL_PARTITION")
        items = [(pid, w * f, tags, "partition") for s in slots for pid, f in s]
        items += [(pid, w * f, r + tags, "inherited") for pid, f, r in self._devolve_male(self.owner, D)]
        return items

    # ---- Settlement (recursive through heirs who die later) --------
    def _settle(self, dec, D, kind, source, amount, inh, top=False):
        self.cur = frozenset({dec})
        if top and self.case.property_type == PropertyType.COPARCENARY:
            items = self._coparcenary_items(D)
        else:
            if self.p[dec].gender == M:
                raw = self._devolve_male(dec, D)
            else:
                raw = self._devolve_female(dec, D, self._category(dec, kind, source, top))
            items = [(pid, f, r, "inherited") for pid, f, r in raw]
        agg: dict = {}
        for pid, f, r, k in items:
            e = agg.setdefault((pid, k), [Fraction(0), set()])
            e[0] += f
            e[1] |= set(r)
        for rid in {x for e in agg.values() for x in e[1]}:
            self.in_force(rid, D)
        heirs = []
        for (pid, k), (f, rules) in sorted(agg.items()):
            if self.p[pid].personal_law != PersonalLaw.HINDU:
                raise Undetermined("NON_HINDU_HEIR")
            heirs.append(TrailHeir(person_id=pid, fraction=f, kind=k, rule_ids=sorted(rules)))
        assert sum(h.fraction for h in heirs) == ONE
        self.trail.append(TrailStep(decedent_id=dec, death_date=D, estate_fraction=amount, heirs=heirs))
        for (pid, k), (f, rules) in sorted(agg.items()):
            a, allr = amount * f, inh | rules
            if self.p[pid].alive:
                self.final[pid] += a
                self.contrib[pid] |= allr
            else:
                self._settle(pid, self.p[pid].death_date, k, dec, a, allr)
                self.cur = frozenset()

    # ---- Entry point ------------------------------------------------
    def preflight(self):
        c, d, fl = self.case, self.case.deceased, self.case.flags
        out = set()
        if d.personal_law != PersonalLaw.HINDU:
            out.add("PERSONAL_LAW_NOT_SUPPORTED")
        if not self.T["HSA_S8_CLASS_I"].in_force(self.D0):
            out.add("DEATH_BEFORE_HSA_1956")
        if c.property_type == PropertyType.COPARCENARY:
            if d.gender == F:
                out.add("COPARCENARY_FEMALE_OWNER")
            elif not self.T["HSA_S6_2005"].in_force(self.D0) and self.D0 >= self.T["HSA_S8_CLASS_I"].effective_from:
                out.add("PRE_2005_COPARCENARY")
        if fl.will_exists:
            out.add("WILL_EXISTS")
        if fl.prior_release:
            out.add("PRIOR_RELEASE")
        if fl.dispute:
            out.add("DISPUTE")
        if fl.tenure_restricted:
            out.add("TENURE_RESTRICTED")
        if fl.prior_partition:
            cutoff = self.T["HSA_S6_PRIOR_PARTITION"].params["cutoff_date"]
            if isinstance(cutoff, str):
                cutoff = date.fromisoformat(cutoff)
            pp = fl.prior_partition
            out.add("PRIOR_PARTITION_REGISTERED_BEFORE_2004_12_20"
                    if pp.registered_deed_or_decree and pp.date < cutoff else "PRIOR_PARTITION_NOT_QUALIFYING")
        return sorted(out)

    def inputs(self):
        c, d = self.case, self.case.deceased
        return {
            "state": c.state.value,
            "deceased": {"id": d.id, "gender": d.gender.value, "death_date": d.death_date.isoformat(),
                         "personal_law": d.personal_law.value},
            "property_type": c.property_type.value,
            "property_source": c.property_source.value,
            "flags": {"will_exists": c.flags.will_exists, "prior_release": c.flags.prior_release,
                      "dispute": c.flags.dispute, "tenure_restricted": c.flags.tenure_restricted,
                      "prior_partition": None if c.flags.prior_partition is None else {
                          "date": c.flags.prior_partition.date.isoformat(),
                          "registered_deed_or_decree": c.flags.prior_partition.registered_deed_or_decree}},
        }


def _undetermined(eng, codes):
    codes = sorted(set(codes))
    lines = ["Hissa could not compute shares automatically for the estate of "
             f"{eng.owner} (died {eng.D0.isoformat()}).", "Reasons:"]
    lines += [f"- {c}: {REASONS.get(c, c)}" for c in codes]
    lines.append(f"Next step: please contact the District Legal Services Authority (DLSA) or an advocate. "
                 "No shares are shown.")
    return SuccessionResult(status=Status.UNDETERMINED, reason_codes=codes, route=ROUTE,
                            inputs_used=eng.inputs(), explanation="\n".join(lines))


def compute(case: FamilyCase) -> SuccessionResult:
    eng = _Engine(case)
    pre = eng.preflight()
    if pre:
        return _undetermined(eng, pre)
    try:
        eng._settle(eng.owner, eng.D0, "inherited", None, ONE, frozenset(), top=True)
    except Undetermined as e:
        return _undetermined(eng, e.codes)

    assumptions = []
    if case.property_type == PropertyType.UNKNOWN:
        assumptions.append(Assumption(
            code="ASSUMED_SEPARATE_PROPERTY",
            text="Assumes separate property; if ancestral, shares may differ - free legal aid is available."))
    if case.property_type == PropertyType.COPARCENARY:
        assumptions.append(Assumption(
            code="NOTIONAL_PARTITION_SCOPE",
            text="Notional partition is taken among the owner and his children (a predeceased child's share going to "
                 "that child's descendants); wife and mother take only through the owner's own share, and a share "
                 "obtained by partition is treated as not 'inherited' for s.15(2). Counsel review pending."))
    if sum(eng.final.values()) != ONE:
        raise RuntimeError("shares do not sum to 1")
    rule_ids = sorted(eng.rules_used | {r for s in eng.contrib.values() for r in s}
                      | {r for st in eng.trail for h in st.heirs for r in h.rule_ids})
    citations = {r: eng.T[r].citation for r in rule_ids}
    inputs = eng.inputs()
    inputs["persons_in_succession"] = sorted({st.decedent_id for st in eng.trail}
                                             | {h.person_id for st in eng.trail for h in st.heirs})
    lines = [f"Estate of {eng.owner} (died {eng.D0.isoformat()}, state {case.state.value}). "
             f"Property treated as {'separate' if case.property_type == PropertyType.UNKNOWN else case.property_type.value}.",
             "Rules applied:"]
    lines += [f"- {r}: {citations[r]}" for r in rule_ids]
    lines.append("Inputs used: " + "; ".join(f"{k}={v}" for k, v in sorted(inputs.items())))
    if assumptions:
        lines.append("Assumptions:")
        lines += [f"- {a.text}" for a in assumptions]
    if len(eng.trail) > 1:
        lines.append("Some heirs died after the owner; their shares were passed on to their own heirs: "
                     + ", ".join(sorted(st.decedent_id for st in eng.trail[1:])) + ".")
    lines.append("These rules are pending sign-off by counsel; this is guidance, not legal advice.")
    text = "\n".join(lines)
    shares = [HeirShare(person_id=pid, share=eng.final[pid], is_minor=eng.p[pid].is_minor,
                        rule_ids=sorted(eng.contrib[pid]), explanation=text)
              for pid in sorted(eng.final)]
    return SuccessionResult(
        status=Status.COMPUTED_WITH_ASSUMPTIONS if assumptions else Status.COMPUTED, shares=shares,
        rule_ids=rule_ids, citations=citations, inputs_used=inputs, assumptions=assumptions,
        trail=eng.trail, explanation=text)
