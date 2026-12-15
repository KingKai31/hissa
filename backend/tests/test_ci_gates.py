"""The grep-style CI gates fail when they should."""
import ast
from pathlib import Path

import banned_words
import check_schema_names as names
import pytest


def test_schema_gate_flags_share_and_estate_in_every_position() -> None:
    sources = [
        "share = 1",
        "class T:\n    estate: int",
        "c = Column('share_pct', Integer)",
        "x = {'estate': 1}",
        "f(share=2)",
        "def share_of(a): ...",
    ]
    for src in sources:
        tree = ast.parse(src)
        assert names._tokens(tree), src


def test_schema_gate_passes_clean_source_and_is_case_insensitive() -> None:
    assert names._tokens(ast.parse("interest = 1\nlabel = 'survey_no'")) == []
    assert names._tokens(ast.parse("Estate = 1"))


def test_schema_gate_scan_reports_and_allowlist_suppresses(tmp_path: Path) -> None:
    (tmp_path / "app").mkdir()
    (tmp_path / "alembic" / "versions").mkdir(parents=True)
    (tmp_path / "app" / "m.py").write_text("share = 1\n", encoding="utf-8")
    assert names.scan(tmp_path, set()) == ["app/m.py:1: share"]
    assert names.scan(tmp_path, {("app/m.py", "share")}) == []


def test_allowlist_entry_without_reason_is_rejected(tmp_path: Path) -> None:
    f = tmp_path / "a.txt"
    f.write_text("app/m.py :: share ::\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        names.load_allowlist(f)


def test_real_backend_has_no_unlisted_share_or_estate() -> None:
    allowed = names.load_allowlist(names.ALLOWLIST)
    assert names.scan(names.BACKEND, allowed) == []


@pytest.mark.parametrize("word", banned_words.BANNED_WORDS)
def test_banned_word_in_refusal_message_fails(word: str) -> None:
    src = f"raise Refusal('code', 'the {word.upper()} thing')"
    assert banned_words.scan_source(src, "x.py")


def test_banned_word_in_http_exception_detail_fails_but_code_argument_does_not() -> None:
    assert banned_words.scan_source("raise HTTPException(404, 'owner missing')", "x.py")
    assert banned_words.scan_source("raise Refusal('heir_code', 'no problem here')", "x.py") == []


def test_whole_word_match_only() -> None:
    assert banned_words.scan_source("raise Refusal('c', 'unclearly cleared')", "x.py") == []


def test_manifest_files_are_scanned_and_missing_manifest_fails(tmp_path: Path) -> None:
    (tmp_path / "app").mkdir()
    (tmp_path / "copy.txt").write_text("Your share is ready\n", encoding="utf-8")
    manifest = tmp_path / "manifest.txt"
    manifest.write_text("copy.txt\n", encoding="utf-8")
    assert banned_words.run(tmp_path, manifest) == ["copy.txt:1: 'share'"]
    assert banned_words.run(tmp_path, tmp_path / "absent.txt")


def _tree(tmp_path: Path, body: str) -> tuple[Path, Path]:
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "c.py").write_text(body, encoding="utf-8")
    manifest = tmp_path / "manifest.txt"
    manifest.write_text("", encoding="utf-8")
    return tmp_path, manifest


ENTRY = "app/c.py :: the heir is told :: reviewed wording needed in a quoted statute\n"


def test_allowlist_passes_only_the_exact_string(tmp_path: Path) -> None:
    root, manifest = _tree(tmp_path, "raise Refusal('c', 'the heir is told')\n")
    allow = tmp_path / "allow.txt"
    allow.write_text(ENTRY, encoding="utf-8")
    assert banned_words.run(root, manifest, allow) == []
    (root / "app" / "c.py").write_text("raise Refusal('c', 'the heir is told now')\n", encoding="utf-8")
    result = banned_words.run(root, manifest, allow)
    assert any("'heir'" in v for v in result) and any("stale allowlist entry" in v for v in result)


def test_new_occurrence_of_an_allowed_string_still_fails(tmp_path: Path) -> None:
    body = "raise Refusal('c', 'the heir is told')\nraise Refusal('d', 'the heir is told')\n"
    root, manifest = _tree(tmp_path, body)
    allow = tmp_path / "allow.txt"
    allow.write_text(ENTRY, encoding="utf-8")
    assert len(banned_words.run(root, manifest, allow)) == 1


def test_allowlist_entry_without_a_reason_is_rejected(tmp_path: Path) -> None:
    allow = tmp_path / "allow.txt"
    for bad in ("app/c.py :: s ::\n", "app/c.py :: s :: \n", "app/c.py :: s\n"):
        allow.write_text(bad, encoding="utf-8")
        with pytest.raises(SystemExit):
            banned_words.load_allowlist(allow)


def test_catalogue_module_strings_are_scanned_but_docstrings_are_not(tmp_path: Path) -> None:
    root, manifest = _tree(tmp_path, '"""Mentions the owner in a docstring."""\nX = "your share is ready"\n')
    modules = tmp_path / "modules.txt"
    modules.write_text("app/c.py\n", encoding="utf-8")
    result = banned_words.run(root, manifest, None, modules)
    assert len(result) == 1 and "'share'" in result[0]
    assert banned_words.run(root, manifest) == []  # not listed: only message calls are scanned


def test_listed_module_that_does_not_exist_fails(tmp_path: Path) -> None:
    root, manifest = _tree(tmp_path, "X = 1\n")
    modules = tmp_path / "modules.txt"
    modules.write_text("app/missing.py\n", encoding="utf-8")
    assert banned_words.run(root, manifest, None, modules)


@pytest.mark.parametrize("phrase", ["officially acknowledged", "legal_review_pending", "Post-mutation reconciliation"])
def test_banned_phrase_in_any_string_fails(tmp_path: Path, phrase: str) -> None:
    root, manifest = _tree(tmp_path, f"STATE = {phrase!r}\n")
    assert banned_words.run(root, manifest)


def test_serialised_messages_are_scanned_in_keys_and_values() -> None:
    assert banned_words.scan_serialised({"a": ["fine", {"owner": "x"}]})
    assert banned_words.scan_serialised({"a": "it is Clear"})
    assert banned_words.scan_serialised({"a": ["searched the register; no entry found"]}) == []


def test_real_backend_passes_with_an_empty_allowlist() -> None:
    assert banned_words.load_allowlist(banned_words.ALLOWLIST) == {}
    assert banned_words.main() == 0


def test_repo_paths_are_scanned_when_present_and_ignored_when_absent(tmp_path: Path) -> None:
    root, manifest = _tree(tmp_path, "X = 1\n")
    optional = tmp_path / "optional.txt"
    optional.write_text("frontend/i18n.ts\n../outside.ts\n", encoding="utf-8")
    assert banned_words.run(root, manifest, None, None, optional, tmp_path) == []
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend" / "i18n.ts").write_text('"A": "Officially acknowledged"\n"B": "A share"\n', encoding="utf-8")
    result = banned_words.run(root, manifest, None, None, optional, tmp_path)
    assert len(result) == 2 and all(v.startswith("frontend/i18n.ts:") for v in result)


def test_the_front_end_catalogues_are_listed() -> None:
    listed = banned_words._listed(banned_words.OPTIONAL)
    assert listed == [f"frontend/src/i18n/{n}.ts" for n in ("en", "kn", "mr")]


def test_underscore_form_of_the_banned_phrase_is_caught() -> None:
    assert banned_words.scan_text('"OFFICIALLY_ACKNOWLEDGED": "x"', "f")
    assert banned_words.scan_text('"LEGAL_REVIEW_PENDING": "x"', "f")
