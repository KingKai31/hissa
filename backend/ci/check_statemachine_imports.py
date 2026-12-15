"""CI gate: the legacy state machine must not gain new importers.

Responsible for: failing when any Python file outside ci/statemachine_importers.txt
imports app.statemachine (absolute or relative form).
Must not: modify files, or allow an allowlisted path that no longer exists.
"""

import ast
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ALLOWLIST = BACKEND / "ci" / "statemachine_importers.txt"
TARGET = "statemachine"
SKIP_DIRS = {".venv", "__pycache__", "node_modules"}


def load_allowlist(path: Path) -> set[str]:
    """Read relative POSIX paths, ignoring blanks and comments."""
    lines = (raw.strip() for raw in path.read_text(encoding="utf-8").splitlines())
    return {line for line in lines if line and not line.startswith("#")}


def imports_target(tree: ast.AST) -> bool:
    """True when the module imports app.statemachine in any spelling."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(a.name == f"app.{TARGET}" or a.name.endswith(f".{TARGET}") for a in node.names):
                return True
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module == f"app.{TARGET}" or module == TARGET or module.endswith(f".{TARGET}"):
                return True
            if module in ("app", "") and any(a.name == TARGET for a in node.names):
                return True
    return False


def find_violations(root: Path, allowed: set[str]) -> list[str]:
    """Return relative paths that import the legacy machine without being allowlisted."""
    found: list[str] = []
    for path in sorted(root.rglob("*.py")):
        rel = path.relative_to(root)
        if SKIP_DIRS & set(rel.parts):
            continue
        key = rel.as_posix()
        if key == f"app/{TARGET}.py":
            continue
        if imports_target(ast.parse(path.read_text(encoding="utf-8"), filename=key)) and key not in allowed:
            found.append(key)
    return found


def main() -> int:
    """Run the gate; exit 1 on a new importer or a stale allowlist entry."""
    allowed = load_allowlist(ALLOWLIST)
    stale = sorted(a for a in allowed if not (BACKEND / a).is_file())
    violations = find_violations(BACKEND, allowed)
    for v in violations:
        print(f"new import of app.statemachine (see issue #26): {v}")
    for s in stale:
        print(f"allowlist entry does not exist; remove it: {s}")
    return 1 if violations or stale else 0


if __name__ == "__main__":
    sys.exit(main())
