"""One-off generator for tests/golden/*.yaml (hand-written cases and expectations). Run: python tests/_mkgold.py tests/golden"""
import sys

import yaml

OUT = sys.argv[1]


def P(id, g, d=None, par=(), sp=(), **kw):
    x = {"id": id, "gender": g, "alive": d is None}
    if d:
        x["death_date"] = d
    if par:
        x["parent_ids"] = list(par)
    if sp:
        x["spouse_ids"] = list(sp)
    x.update(kw)
    return x


def O(g, d, law="HINDU", par=(), sp=()):
    x = {"id": "owner", "gender": g, "death_date": d, "personal_law": law}
    if par:
        x["parent_ids"] = list(par)
    if sp:
        x["spouse_ids"] = list(sp)
    return x


def C(owner, persons, pt="separate", src=None, flags=None, state="MH"):
    c = {"state": state, "deceased": owner, "property_type": pt, "persons": persons}
    if src:
        c["property_source"] = src
    if flags:
        c["flags"] = flags
    return c


cases = []


def add(name, reasoning, case, **exp):
    cases.append((name, reasoning, case, exp))


fam = [P("W", "F", sp=["owner"]), P("S", "M", par=["owner", "W"]), P("D", "F", par=["owner", "W"])]
add("g01_widow_two_children", "Widow, son and daughter each take one equal Class I share under s.10 Rules 1-2: 1/3 each.",
    C(O("M", "2015-03-01"), fam), status="COMPUTED", shares={"W": "1/3", "S": "1/3", "D": "1/3"},
    rules=["HSA_S8_CLASS_I", "HSA_S10_R1", "HSA_S10_R2"])
add("g02_widow_children_mother", "Widow, son, daughter and mother are four Class I units: 1/4 each.",
    C(O("M", "2016-05-01", par=["Mo"]), fam + [P("Mo", "F")]), status="COMPUTED",
    shares={"W": "1/4", "S": "1/4", "D": "1/4", "Mo": "1/4"})
add("g03_two_widows_one_son", "Both widows together take one share (1/4 each) and the son the other half (s.10 Rules 1-2).",
    C(O("M", "2014-01-10"), [P("W1", "F", sp=["owner"]), P("W2", "F", sp=["owner"]), P("S", "M", par=["owner", "W1"])]),
    status="COMPUTED", shares={"W1": "1/4", "W2": "1/4", "S": "1/2"})
add("g04_predeceased_son_branch",
    "Owner's widow, daughter and the predeceased son's branch are three units (1/3); inside the branch widow and two children split equally (1/9 each, s.10 Rule 4). K2 is a minor.",
    C(O("M", "2012-06-01"), [P("W", "F", sp=["owner"]), P("D", "F", par=["owner", "W"]),
                             P("S", "M", "2005-02-02", par=["owner", "W"]), P("SW", "F", sp=["S"]),
                             P("K1", "M", par=["S", "SW"]), P("K2", "F", par=["S", "SW"], is_minor=True)]),
    status="COMPUTED", shares={"W": "1/3", "D": "1/3", "SW": "1/9", "K1": "1/9", "K2": "1/9"}, minors=["K2"],
    rules=["HSA_S10_R3", "HSA_S10_R4"])
add("g05_predeceased_daughter_branch",
    "A predeceased daughter's children take her half between them (1/4 each); her husband is not an heir; son takes 1/2.",
    C(O("M", "2012-06-01"), [P("S", "M", par=["owner"]), P("D", "F", "2008-01-01", par=["owner"], sp=["DH"]),
                             P("DH", "M"), P("G1", "M", par=["D", "DH"]), P("G2", "F", par=["D", "DH"])]),
    status="COMPUTED", shares={"S": "1/2", "G1": "1/4", "G2": "1/4"})
add("g06_chain_son_dies_after",
    "Owner's estate: widow 1/2, son 1/2. Son dies 2012: his 1/2 goes to his wife, child and mother (1/6 each). Widow ends with 2/3.",
    C(O("M", "2010-01-01"), [P("W", "F", sp=["owner"]), P("S", "M", "2012-01-01", par=["owner", "W"]),
                             P("SW", "F", sp=["S"]), P("K", "F", par=["S", "SW"])]),
    status="COMPUTED", shares={"W": "2/3", "SW": "1/6", "K": "1/6"})
add("g07_daughter_dies_childless_s15_2a",
    "Daughter's 1/3 came from her father and she dies childless: s.15(2)(a) sends it to the father's heirs (widow and son, 1/2 each) = 1/6 each. W 1/2, S 1/2.",
    C(O("M", "2010-01-01"), [P("W", "F", sp=["owner"]), P("S", "M", par=["owner", "W"]),
                             P("D", "F", "2012-01-01", par=["owner", "W"])]),
    status="COMPUTED", shares={"W": "1/2", "S": "1/2"}, rules=["HSA_S15_2_A", "HSA_S16_R3"])
add("g08_female_husband_source_s15_2b",
    "Childless widow's property came from her husband: s.15(2)(b) goes to the husband's heirs (his mother, Class I), not her own parent.",
    C(O("F", "2018-04-01", par=["FF"]), [P("H", "M", "2010-01-01", sp=["owner"], par=["HM"]), P("HM", "F"), P("FF", "M")],
      src="husband"),
    status="COMPUTED", shares={"HM": "1"}, rules=["HSA_S15_2_B"])
add("g09_female_father_source_s15_2a",
    "Unmarried childless woman, property from father: s.15(2)(a) goes to the father's heirs: his widow (her mother) and son, 1/2 each.",
    C(O("F", "2018-04-01", par=["FF", "FM"]), [P("FF", "M", "2005-01-01", sp=["FM"]), P("FM", "F"),
                                               P("B", "M", par=["FF", "FM"])], src="father"),
    status="COMPUTED", shares={"FM": "1/2", "B": "1/2"}, rules=["HSA_S15_2_A"])
add("g10_female_with_issue_husband",
    "Female owner: husband, son, daughter and predeceased son's child are four s.15(1)(a) units, 1/4 each; source irrelevant as issue exist.",
    C(O("F", "2019-09-01", sp=["H"]), [P("H", "M"), P("S", "M", par=["owner", "H"]), P("D", "F", par=["owner", "H"]),
                                       P("S2", "M", "2015-01-01", par=["owner", "H"]), P("G", "F", par=["S2"])]),
    status="COMPUTED", shares={"H": "1/4", "S": "1/4", "D": "1/4", "G": "1/4"}, rules=["HSA_S15_1_A", "HSA_S16_R2"])
add("g11_female_other_source_parents", "Childless unmarried woman, own acquisition: s.15(1)(c) mother and father take equally.",
    C(O("F", "2020-02-02", par=["FF", "FM"]), [P("FF", "M", sp=["FM"]), P("FM", "F")], src="other"),
    status="COMPUTED", shares={"FF": "1/2", "FM": "1/2"}, rules=["HSA_S15_1_C"])
add("g12_female_other_source_husband_heirs_class2",
    "Childless widow, own acquisition: s.15(1)(b) heirs of husband; with no Class I heir the husband's living father (Class II entry I) takes all.",
    C(O("F", "2018-04-01", par=["FF"]), [P("H", "M", "2000-01-01", sp=["owner"], par=["HF"]), P("HF", "M"), P("FF", "M")],
      src="other"),
    status="COMPUTED", shares={"HF": "1"}, rules=["HSA_S15_1_B", "HSA_SCH_CL2_I"])
add("g13_female_source_unknown", "Childless unmarried woman with unknown source of property: s.15(2) cannot be applied.",
    C(O("F", "2020-02-02", par=["FF"]), [P("FF", "M")], src="unknown"), status="UNDETERMINED",
    reasons=["SOURCE_OF_PROPERTY_UNKNOWN"])
add("g14_class2_father", "No Class I heir: Class II entry I, the living father, takes all.",
    C(O("M", "2016-01-01", par=["FA"]), [P("FA", "M")]), status="COMPUTED", shares={"FA": "1"}, rules=["HSA_SCH_CL2_I"])
add("g15_class2_siblings", "Father dead, so Class II entry II: full brother and full sister take 1/2 each.",
    C(O("M", "2016-01-01", par=["FA", "MO"]), [P("FA", "M", "1990-01-01", sp=["MO"]), P("MO", "F", "1995-01-01"),
                                               P("B", "M", par=["FA", "MO"]), P("Sis", "F", par=["FA", "MO"])]),
    status="COMPUTED", shares={"B": "1/2", "Sis": "1/2"}, rules=["HSA_SCH_CL2_II"])
add("g16_class2_nephew_niece", "No sibling alive: Class II entry IV, brother's son and sister's daughter, 1/2 each.",
    C(O("M", "2016-01-01", par=["FA", "MO"]), [P("FA", "M", "1990-01-01", sp=["MO"]), P("MO", "F", "1995-01-01"),
                                               P("Br", "M", "2000-01-01", par=["FA", "MO"]),
                                               P("Sr", "F", "2001-01-01", par=["FA", "MO"]),
                                               P("N", "M", par=["Br"]), P("ND", "F", par=["Sr"])]),
    status="COMPUTED", shares={"N": "1/2", "ND": "1/2"}, rules=["HSA_SCH_CL2_IV"])
add("g17_beyond_class_ii", "No Class I or Class II heir at all: agnates/cognates not supported.",
    C(O("M", "2014-01-01"), []), status="UNDETERMINED", reasons=["BEYOND_CLASS_II"])
add("g18_coparcenary_post_2005",
    "Died 2010: notional partition among owner, son, daughter (1/3 each); owner's 1/3 splits widow/son/daughter 1/9 each: W 1/9, S 4/9, D 4/9 (Vineeta Sharma).",
    C(O("M", "2010-01-01"), fam, pt="coparcenary"), status="COMPUTED_WITH_ASSUMPTIONS",
    shares={"W": "1/9", "S": "4/9", "D": "4/9"}, assumptions=["NOTIONAL_PARTITION_SCOPE"],
    rules=["HSA_S6_2005", "HSA_S6_NOTIONAL_PARTITION"])
add("g19_coparcenary_pre_2005", "Owner died 2003 (before 9-9-2005): older coparcenary law not supported.",
    C(O("M", "2003-05-01"), fam, pt="coparcenary"), status="UNDETERMINED", reasons=["PRE_2005_COPARCENARY"])
add("g20_unknown_property_type",
    "Same family as g01 but property type unknown: computed as separate property with a shown assumption.",
    C(O("M", "2015-03-01"), fam, pt="unknown", state="KA"), status="COMPUTED_WITH_ASSUMPTIONS",
    shares={"W": "1/3", "S": "1/3", "D": "1/3"}, assumptions=["ASSUMED_SEPARATE_PROPERTY"])
add("g21_muslim_owner", "Muslim personal law governs: not supported.",
    C(O("M", "2015-03-01", "MUSLIM"), fam), status="UNDETERMINED", reasons=["PERSONAL_LAW_NOT_SUPPORTED"])
add("g22_will_and_release", "A will and a release both exist: both reasons reported.",
    C(O("M", "2015-03-01"), fam, flags={"will_exists": True, "prior_release": True}), status="UNDETERMINED",
    reasons=["WILL_EXISTS", "PRIOR_RELEASE"])
add("g23_dispute_and_tenure", "Dispute and tenure restriction: both reasons reported.",
    C(O("M", "2015-03-01"), fam, flags={"dispute": True, "tenure_restricted": True}), status="UNDETERMINED",
    reasons=["DISPUTE", "TENURE_RESTRICTED"])
add("g24_partition_registered_pre_2004",
    "Registered partition dated 2001 (before 20-12-2004) may defeat the daughter's share: advocate needed.",
    C(O("M", "2012-03-01"), fam, pt="coparcenary",
      flags={"prior_partition": {"date": "2001-03-04", "registered_deed_or_decree": True}}),
    status="UNDETERMINED", reasons=["PRIOR_PARTITION_REGISTERED_BEFORE_2004_12_20"])
add("g25_partition_unregistered",
    "Unregistered 2001 partition does not defeat a daughter's share but still needs legal review.",
    C(O("M", "2012-03-01"), fam, pt="coparcenary",
      flags={"prior_partition": {"date": "2001-03-04", "registered_deed_or_decree": False}}),
    status="UNDETERMINED", reasons=["PRIOR_PARTITION_NOT_QUALIFYING"])

for name, reasoning, case, exp in cases:
    doc = {"id": name, "advocate_reviewed": False, "reasoning": reasoning, "case": case, "expected": exp}
    with open(f"{OUT}/{name}.yaml", "w", encoding="utf-8") as fh:
        fh.write(f"# {reasoning}\n")
        yaml.safe_dump(doc, fh, sort_keys=False, width=200)
print(len(cases))
