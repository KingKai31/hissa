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


def test_gate_currently_fails_on_existing_claimant_messages() -> None:
    """Stub is live: existing refusal messages still say 'heir'; Stream F rewrites them."""
    assert banned_words.main() == 1
