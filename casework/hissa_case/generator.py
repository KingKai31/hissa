"""Seeded synthetic family generator: MH and KA naming patterns, Latin + Devanagari/Kannada.

Expected stall codes follow from the requested features by construction, not from the classifier."""
import random
from dataclasses import dataclass
from datetime import date

from hissa_rules.models import Gender, PropertyType, State

from .models import (CaseInput, DeceasedDecl, FamilyDeclaration, LandRecord, Member, MutationEntry)

FEATURES = ("migrant", "unlisted_daughter", "objection", "name_mismatch", "multigen", "tenure", "pacs",
            "dispute", "will", "initials")
FEATURE_CODES = {"migrant": "migrant_heir", "unlisted_daughter": "daughter_not_listed",
                 "objection": "objection_risk", "dispute": "objection_risk", "will": "objection_risk",
                 "name_mismatch": "name_mismatch", "multigen": "multi_generation", "tenure": "tenure_flag",
                 "pacs": "pacs_dues_nominee"}
CODE_ORDER = ["migrant_heir", "daughter_not_listed", "objection_risk", "name_mismatch", "multi_generation",
              "tenure_flag", "pacs_dues_nominee"]
DLSA_FEATURES = {"dispute", "will", "tenure"}

LEX = {
    "MH": {
        "native": "devanagari",
        "m": [("Ramesh", "रमेश"), ("Suresh", "सुरेश"), ("Ganesh", "गणेश"), ("Prakash", "प्रकाश"),
              ("Mahesh", "महेश"), ("Vijay", "विजय"), ("Sanjay", "संजय"), ("Anil", "अनिल"),
              ("Vitthal", "विठ्ठल")],
        "f": [("Sunita", "सुनीता"), ("Sunanda", "सुनंदा"), ("Lata", "लता"), ("Mangal", "मंगल"),
              ("Shobha", "शोभा"), ("Anita", "अनिता"), ("Rekha", "रेखा"), ("Vandana", "वंदना"),
              ("Savita", "सविता")],
        "s": [("Patil", "पाटील"), ("Deshmukh", "देशमुख"), ("Jadhav", "जाधव"), ("Pawar", "पवार"),
              ("Shinde", "शिंदे"), ("Kulkarni", "कुलकर्णी"), ("More", "मोरे"), ("Gaikwad", "गायकवाड"),
              ("Salunkhe", "साळुंखे")],
        "places": ["Wadgaon", "Shirur", "Karjat", "Pandhare"],
    },
    "KA": {
        "native": "kannada",
        "m": [("Manjunath", "ಮಂಜುನಾಥ"), ("Ramegouda", "ರಾಮೇಗೌಡ"), ("Shivakumar", "ಶಿವಕುಮಾರ್"),
              ("Basavaraj", "ಬಸವರಾಜ"), ("Nagaraj", "ನಾಗರಾಜ"), ("Mallesh", "ಮಲ್ಲೇಶ"),
              ("Venkatesh", "ವೆಂಕಟೇಶ"), ("Prakash", "ಪ್ರಕಾಶ"), ("Siddappa", "ಸಿದ್ದಪ್ಪ")],
        "f": [("Lakshmamma", "ಲಕ್ಷ್ಮಮ್ಮ"), ("Parvathi", "ಪಾರ್ವತಿ"), ("Gouramma", "ಗೌರಮ್ಮ"),
              ("Savitha", "ಸವಿತ"), ("Shantha", "ಶಾಂತ"), ("Rathnamma", "ರತ್ನಮ್ಮ"), ("Kavitha", "ಕವಿತ"),
              ("Sharada", "ಶಾರದ"), ("Jayamma", "ಜಯಮ್ಮ")],
        "s": [],
        "places": ["Hosahalli", "Channapatna", "Mandya", "Kolar"],
    },
}
AWAY = ["Pune", "Mumbai", "Dubai", "Bengaluru", "Hyderabad"]


@dataclass(frozen=True)
class Generated:
    input: CaseInput
    expected_codes: list[str]
    expected_route: str


def expected_for(features) -> tuple[list[str], str]:
    codes = {FEATURE_CODES[f] for f in features if f in FEATURE_CODES}
    route = "DLSA" if DLSA_FEATURES & set(features) else ("HISSA_CASE" if codes else "FREE_CAMP")
    return [c for c in CODE_ORDER if c in codes], route


def _render(state, scr, first, anchor, sur, male, initials=False):
    """first/anchor/sur are (latin, native) entries or None. MH: first anchor surname. KA: father first / first husband."""
    i = 0 if scr == "latin" else 1
    pick = lambda e: e[i] if e else None  # noqa: E731
    if initials:
        ini = lambda e: e[0][0] + "."  # noqa: E731
        parts = ([ini(first), ini(anchor), pick(sur)] if state == "MH" else [ini(anchor), pick(first)])
    elif state == "MH":
        parts = [pick(first), pick(anchor), pick(sur)]
    else:
        parts = [pick(anchor), pick(first)] if male else [pick(first), pick(anchor)]
    return " ".join(p for p in parts if p)


def generate_case(seed: int, state: State, features=(), script: str = "latin", record_script: str | None = None) -> Generated:
    fs = frozenset(features)
    bad = fs - set(FEATURES)
    if bad:
        raise ValueError(f"unknown features {sorted(bad)}")
    st = state.value
    lex = LEX[st]
    native = "native"
    rng = random.Random(f"hissa-{seed}-{st}")
    rs = "latin" if "initials" in fs else (record_script or rng.choice(["latin", native]))
    ms = rng.sample(lex["m"], 9)
    fm = rng.sample(lex["f"], 9)
    sn = rng.sample(lex["s"], 4) if lex["s"] else [None] * 4
    d, gf, husb1, husb2 = ms[0], ms[1], ms[2], ms[3]
    sons_f = ms[4:4 + rng.randint(2, 3)]
    wife, dgs_f = fm[0], fm[1:1 + rng.randint(1, 2)]
    S = sn[0]

    def R(scr, first, anchor, sur, male, ini=False):
        return _render(st, scr, first, anchor, sur, male, ini)

    def N(first, anchor, sur, male):  # declaration-script name
        return R(script, first, anchor, sur, male)

    def RN(first, anchor, sur, male):  # record-script name
        return R(rs, first, anchor, sur, male)

    dec_name = N(d, gf, S, True)
    rec_name = RN(d, gf, S, True)
    if "name_mismatch" in fs:
        rec_name = RN(d, None, S, True)  # father's name dropped on the record
    elif "initials" in fs:
        rec_name = R("latin", d, gf, S, True, ini=True)
    dyear = rng.randint(2008, 2022)
    ddate = date(dyear, rng.randint(1, 12), rng.randint(1, 28))

    members: list[Member] = []
    away = rng.choice(AWAY)
    village = rng.choice(lex["places"])
    listed: list[str] = []
    sons_alive = list(sons_f)
    multigen = "multigen" in fs
    dead_son = sons_alive.pop(0) if multigen else None

    members.append(Member(id="W", name=N(wife, d, S, False), relation="spouse", gender=Gender.F, residence=village))
    listed.append(RN(wife, d, S, False))
    migrant_done = False
    for k, s in enumerate(sons_alive, start=2 if multigen else 1):
        mig = "migrant" in fs and not migrant_done
        migrant_done = migrant_done or mig
        members.append(Member(id=f"S{k}", name=N(s, d, S, True), relation="son", gender=Gender.M,
                              migrated=mig, residence=away if mig else village))
        listed.append(RN(s, d, S, True))
    daughters = []
    for k, (df, hs, hsur) in enumerate(zip(dgs_f, (husb1, husb2), (sn[1], sn[2])), start=1):
        members.append(Member(id=f"Dg{k}", name=N(df, hs, hsur, False), relation="daughter",
                              gender=Gender.F, residence=rng.choice(lex["places"])))
        daughters.append(RN(df, hs, hsur, False))
    omit = daughters[0] if "unlisted_daughter" in fs else None
    listed += [n for n in daughters if n != omit]

    if multigen:
        members.append(Member(id="S1", name=N(dead_son, d, S, True), relation="son", gender=Gender.M, alive=False,
                              death_date=date(rng.randint(2000, 2006), rng.randint(1, 12), rng.randint(1, 28))))
        gk, gd = fm[5], fm[6]
        w1 = fm[7]
        gs = ms[8]
        members += [
            Member(id="W1", name=N(w1, dead_son, S, False), relation="spouse", gender=Gender.F, spouse_of="S1",
                   residence=village),
            Member(id="G1", name=N(gs, dead_son, S, True), relation="son", gender=Gender.M, parent="S1",
                   residence=village),
            Member(id="G2", name=N(gk, dead_son, S, False), relation="daughter", gender=Gender.F, parent="S1",
                   residence=village),
        ]
        listed += [RN(w1, dead_son, S, False), RN(gs, dead_son, S, True), RN(gk, dead_son, S, False)]

    kids = len([m for m in members if m.relation in ("son", "daughter") and m.parent is None])
    mutations = [MutationEntry(date=date(1996, 4, 12), kind="inheritance", from_name=RN(gf, None, S, True),
                               to_name=rec_name)]
    if "objection" in fs:
        mutations.append(MutationEntry(date=date(dyear + 1, 3, 9), kind="objection",
                                       note="objection lodged by neighbouring holder"))
    rec = LandRecord(
        state=state, owners=[rec_name], mutations=mutations, listed_heirs=listed,
        property_type=PropertyType.SEPARATE,
        tenure_restricted="tenure" in fs,
        tenure_note=("Bhumiswami-2 (new tenure) land" if st == "MH" else "Granted land (PTCL Act)") if "tenure" in fs else None,
        pacs_dues="pacs" in fs,
        pacs_nominee=RN(sons_alive[0], d, S, True) if "pacs" in fs else None,
        objection_filed="objection" in fs, dispute="dispute" in fs, will_exists="will" in fs,
    )
    dd = DeceasedDecl(name=dec_name, gender=Gender.M, death_date=ddate, religion="Hindu", married=True,
                      declared_children=kids)
    codes, route = expected_for(fs)
    ci = CaseInput(id=f"syn-{st.lower()}-{seed}", record=rec, family=FamilyDeclaration(deceased=dd, members=members))
    return Generated(input=ci, expected_codes=codes, expected_route=route)
