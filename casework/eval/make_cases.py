"""Regenerates eval/cases/*.yaml from the seeded generator. Run from casework/: python eval/make_cases.py
Existing human_codes are preserved. Writes only into eval/cases/."""
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hissa_case  # noqa: E402,F401
from hissa_case.generator import generate_case  # noqa: E402
from hissa_rules.models import State  # noqa: E402

MH, KA = State.MH, State.KA
SINGLE = ["migrant", "unlisted_daughter", "objection", "name_mismatch", "multigen", "tenure", "pacs", "dispute", "will"]
SPECS: list[tuple[State, tuple[str, ...], str]] = [  # (state, features, declaration script)
    (MH, (), "latin"), (MH, (), "native"), (KA, (), "latin"), (KA, (), "native"),
    (MH, ("initials",), "latin"), (KA, ("initials",), "latin"),
]
SPECS += [(s, (f,), "latin" if i % 2 == 0 else "native") for i, f in enumerate(SINGLE) for s in (MH, KA)]
SPECS += [
    (MH, ("migrant", "unlisted_daughter"), "latin"), (KA, ("multigen", "unlisted_daughter"), "native"),
    (MH, ("name_mismatch", "objection"), "native"), (KA, ("pacs", "migrant"), "latin"),
    (MH, ("multigen", "migrant", "pacs"), "latin"), (KA, ("tenure", "pacs"), "native"),
    (MH, ("dispute", "migrant"), "native"), (KA, ("will", "name_mismatch"), "latin"),
    (KA, ("unlisted_daughter", "name_mismatch", "migrant"), "latin"), (MH, ("multigen", "name_mismatch"), "native"),
    (KA, ("migrant", "unlisted_daughter", "objection", "name_mismatch", "multigen", "pacs"), "latin"),
]
assert len(SPECS) == 35

if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "cases"
    out.mkdir(exist_ok=True)
    for i, (state, feats, script) in enumerate(SPECS, start=1):
        g = generate_case(100 + i, state, feats, script)
        f = out / f"case_{i:02d}.yaml"
        human = None
        if f.exists():
            human = yaml.safe_load(f.read_text(encoding="utf-8")).get("human_codes")
        doc = {"id": g.input.id, "features": list(feats), "expected_codes": g.expected_codes,
               "expected_route": g.expected_route, "human_codes": human,
               "input": g.input.model_dump(mode="json")}
        f.write_text("# human_codes: second label column. null = unlabelled; [] = no codes; else list of stall codes.\n"
                     + yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"wrote {len(SPECS)} cases")
