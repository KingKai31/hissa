"""Default pack, wording and gate: pure unit tests, no database."""
import ast
import dataclasses
import json
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import banned_words
import pytest

from app.domain import share_gate, wording
from app.domain.pack import DefaultPack, MutationBanner, NegativeSearch, standing
from app.domain.share_gate import GateFacts, Precondition, evaluate
from app.interface.pack_json import pack_to_json

FRACTION = re.compile(r"\d+\s*/\s*\d+|\d+\s*%")
T0 = datetime(2026, 12, 1, tzinfo=UTC)


def _pack(**kw) -> DefaultPack:
    base = dict(case_id=uuid4(), issued_at=T0, standing=standing(T0, None, None))
    return DefaultPack(**{**base, **kw})


def _all_true() -> GateFacts:
    return GateFacts(**{f.name: True for f in dataclasses.fields(GateFacts)})


def test_every_precondition_has_a_fact_and_a_reason() -> None:
    names = {f.name for f in dataclasses.fields(GateFacts)}
    assert {p.value.removeprefix("gate_") for p in Precondition} == names
    assert set(share_gate.REASONS) == set(Precondition) and len(Precondition) == 14


def test_gate_opens_only_when_all_facts_hold() -> None:
    assert evaluate(_all_true()).open


@pytest.mark.parametrize("name", [f.name for f in dataclasses.fields(GateFacts)])
@pytest.mark.parametrize("bad", [False, None])
def test_one_unmet_or_unknown_precondition_closes_the_gate(name: str, bad: bool | None) -> None:
    r = evaluate(dataclasses.replace(_all_true(), **{name: bad}))
    assert not r.open
    assert [u.code.value for u in r.unmet] == ["gate_" + name]
    assert r.unmet[0].reason == share_gate.REASONS[r.unmet[0].code]


def test_default_facts_leave_every_precondition_unmet() -> None:
    assert len(evaluate(GateFacts()).unmet) == len(Precondition)


def test_truthy_but_not_true_does_not_satisfy() -> None:
    assert not evaluate(dataclasses.replace(_all_true(), identity_linked=1)).open  # type: ignore[arg-type]


def test_default_pack_has_no_figure_and_no_figure_shaped_field() -> None:
    names = {f.name for f in dataclasses.fields(DefaultPack)}
    assert not any(k in n for n in names for k in ("share", "fraction", "figure", "portion", "percent"))
    body = json.dumps(pack_to_json(_pack(mutation_banner=MutationBanner())))
    assert not FRACTION.search(body) and "share" not in body.lower()


def test_banner_quotes_both_judgments_verbatim() -> None:
    b = pack_to_json(_pack(mutation_banner=MutationBanner()))["mutation_banner"]
    pairs = {(q["source"], q["text"]) for q in b["quotes"]}
    assert ("Bhimabai Mahadeo Kambekar", "does not create or extinguish the title over such land") in pairs
    assert ("Karam Singh v. Amarjit Singh, 2025 INSC 1238", "mutation entries do not confer title") in pairs


def test_evidence_card_is_three_phrases() -> None:
    assert len(pack_to_json(_pack())["evidence_card"]) == 3


def test_negative_search_wording_is_exact_and_never_clear() -> None:
    s = NegativeSearch("Bhoomi mutation register", date(2026, 12, 14)).statement()
    assert s == "searched Bhoomi mutation register on 2026-12-14; no entry found"
    assert "clear" not in s.lower()


def test_pack_is_stale_when_evidence_changes_after_issue() -> None:
    assert not standing(T0, T0, None).stale
    assert not standing(T0, None, None).stale
    st = standing(T0, T0 + timedelta(seconds=1), None)
    assert st.stale and wording.STALE_NOTE in st.notes


def test_superseded_pack_says_so() -> None:
    newer = uuid4()
    body = pack_to_json(_pack(standing=standing(T0, None, newer)))
    assert body["superseded_by"] == str(newer) and wording.SUPERSEDED_NOTE in body["standing_notes"]


def test_record_check_rename() -> None:
    body = pack_to_json(_pack())
    assert body["record_check"] == "Post-mutation record check"
    assert "reconciliation" not in json.dumps(body).lower()


def test_no_banned_word_in_the_serialised_pack_or_gate_reasons() -> None:
    full = pack_to_json(_pack(mutation_banner=MutationBanner(),
                              negative_searches=(NegativeSearch("a register", date(2026, 1, 2)),),
                              standing=standing(T0, T0 + timedelta(days=1), uuid4())))
    assert banned_words.scan_serialised(full) == []
    assert banned_words.scan_serialised(list(share_gate.REASONS.values())) == []
    consts = [v for k, v in vars(wording).items() if k.isupper() and isinstance(v, str)]
    assert banned_words.scan_serialised(consts) == []


def test_forbidden_labels_are_gone_from_wording() -> None:
    text = " ".join(v for v in vars(wording).values() if isinstance(v, str)).lower()
    assert "officially acknowledged" not in text and "legal_review_pending" not in text


# ---- what the schema-name allow-list makes the gate blind to ------------------------------------
APP = Path(__file__).resolve().parents[1] / "app"
FIGURE_ATTRS = {"share", "shares"}
ONLY_READER = {("app/output.py", "get_gated_figure")}


def _enclosing_functions(tree: ast.AST) -> dict[int, str]:
    owner: dict[int, str] = {}
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for n in ast.walk(fn):
                owner[id(n)] = fn.name
    return owner


def test_only_the_gated_handler_reads_a_figure_from_the_rules_engine() -> None:
    readers: set[tuple[str, str]] = set()
    for path in sorted(APP.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        owner = _enclosing_functions(tree)
        rel = "app/" + path.relative_to(APP).as_posix()
        readers |= {(rel, owner.get(id(n), "<module>")) for n in ast.walk(tree)
                    if isinstance(n, ast.Attribute) and n.attr in FIGURE_ATTRS}
    assert readers == ONLY_READER


def test_pack_building_and_rendering_never_touch_the_rules_engine() -> None:
    for rel in ("domain/pack.py", "domain/wording.py", "interface/pack_json.py"):
        tree = ast.parse((APP / rel).read_text(encoding="utf-8"))
        imported = {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        imported |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        assert not any(m.startswith("hissa_rules") for m in imported), rel
    tree = ast.parse((APP / "output.py").read_text(encoding="utf-8"))
    for fn in ast.walk(tree):
        if isinstance(fn, ast.FunctionDef) and fn.name in {"build_pack", "render_family_view", "get_pack"}:
            called = {n.func.id for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
            assert "compute" not in called, fn.name
