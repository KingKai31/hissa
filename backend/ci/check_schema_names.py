"""CI gate: no schema field named `share` or `estate`.

Responsible for: scanning Python schema sources (models, migrations, request and
response models, infrastructure tables) for identifiers or string literals that
contain `share` or `estate`, except entries in ci/schema_name_allowlist.txt.
Must not: modify files, or pass when the allowlist has an entry without a reason.
"""
import ast
import re
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
SCAN_ROOTS = ("app", "alembic/versions")
BANNED = re.compile(r"share|estate", re.IGNORECASE)
IDENTIFIER_LIKE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
ALLOWLIST = BACKEND / "ci" / "schema_name_allowlist.txt"


def load_allowlist(path: Path) -> set[tuple[str, str]]:
    """Parse `relative/path.py :: token :: reason` lines; a missing reason is an error."""
    allowed: set[tuple[str, str]] = set()
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("::")]
        if len(parts) != 3 or not all(parts):
            raise SystemExit(f"allowlist entry needs 'file :: token :: reason': {line!r}")
        allowed.add((parts[0], parts[1]))
    return allowed


def _tokens(tree: ast.AST) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and BANNED.search(node.id):
            found.append((node.lineno, node.id))
        elif isinstance(node, ast.Attribute) and BANNED.search(node.attr):
            found.append((node.lineno, node.attr))
        elif isinstance(node, ast.arg) and BANNED.search(node.arg):
            found.append((node.lineno, node.arg))
        elif isinstance(node, ast.keyword) and node.arg and BANNED.search(node.arg):
            found.append((node.lineno, node.arg))
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)) and BANNED.search(node.name):
            found.append((node.lineno, node.name))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if IDENTIFIER_LIKE.fullmatch(node.value) and BANNED.search(node.value):
                found.append((node.lineno, node.value))
    return found


def scan(root: Path, allowed: set[tuple[str, str]]) -> list[str]:
    """Return violations as `path:line: token` strings."""
    violations: list[str] = []
    for scan_root in SCAN_ROOTS:
        for path in sorted((root / scan_root).rglob("*.py")):
            rel = path.relative_to(root).as_posix()
            for line, token in _tokens(ast.parse(path.read_text(encoding="utf-8"))):
                if (rel, token) not in allowed:
                    violations.append(f"{rel}:{line}: {token}")
    return violations


def main() -> int:
    violations = scan(BACKEND, load_allowlist(ALLOWLIST))
    for v in violations:
        print(v)
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
