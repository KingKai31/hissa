"""Path traversal is refused."""
from pathlib import Path

import pytest

from app.infrastructure.safe_paths import PathEscapeError, resolve_within


def test_inside_path_resolves(tmp_path: Path) -> None:
    assert resolve_within(tmp_path, "a", "b.bin") == (tmp_path / "a" / "b.bin").resolve()


@pytest.mark.parametrize("parts", [("..", "x"), ("a", "..", "..", "x"), ("/etc/passwd",)])
def test_traversal_refused(tmp_path: Path, parts: tuple[str, ...]) -> None:
    base = tmp_path / "base"
    base.mkdir()
    with pytest.raises(PathEscapeError):
        resolve_within(base, *parts)


def test_sibling_prefix_directory_refused(tmp_path: Path) -> None:
    base = tmp_path / "data"
    (tmp_path / "data-evil").mkdir()
    base.mkdir()
    with pytest.raises(PathEscapeError):
        resolve_within(base, "..", "data-evil", "f")
