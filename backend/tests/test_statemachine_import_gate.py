"""The legacy state machine import gate: passes on the repo, fails on a new importer."""

from pathlib import Path

from check_statemachine_imports import find_violations, load_allowlist, main


def test_repo_passes_gate() -> None:
    assert main() == 0


def test_new_relative_importer_is_flagged(tmp_path: Path) -> None:
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "statemachine.py").write_text("x = 1\n")
    (tmp_path / "app" / "newmod.py").write_text("from .statemachine import State\n")
    (tmp_path / "app" / "other.py").write_text("from app.statemachine import State\n")
    (tmp_path / "app" / "third.py").write_text("from app import statemachine\n")
    (tmp_path / "app" / "fine.py").write_text("import os\n")
    assert find_violations(tmp_path, set()) == ["app/newmod.py", "app/other.py", "app/third.py"]
    assert find_violations(tmp_path, {"app/newmod.py", "app/other.py", "app/third.py"}) == []


def test_allowlist_parses_comments() -> None:
    assert "app/services.py" in load_allowlist(
        Path(__file__).resolve().parents[1] / "ci" / "statemachine_importers.txt"
    )
