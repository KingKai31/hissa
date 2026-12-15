"""CI gate (stub, Stream F extends): banned words in claimant-facing strings.

Responsible for: failing the build when verified, confirmed, official, clear,
heir, share or owner appears as a whole word in a claimant-facing string.
Claimant-facing here means: the message of a Refusal(...), the detail of an
HTTPException(...), and every line of the files listed in
ci/claimant_facing_paths.txt.
Must not: modify files. Stream F owns widening the claimant-facing set.
"""
import ast
import re
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
BANNED_WORDS = ("verified", "confirmed", "official", "clear", "heir", "share", "owner")
BANNED = re.compile(r"\b(" + "|".join(BANNED_WORDS) + r")\b", re.IGNORECASE)
MESSAGE_CALLS = {"Refusal": (1, "message"), "HTTPException": (1, "detail")}
MANIFEST = BACKEND / "ci" / "claimant_facing_paths.txt"


def _strings(node: ast.AST) -> list[tuple[int, str]]:
    return [(n.lineno, n.value) for n in ast.walk(node)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def scan_source(source: str, name: str) -> list[str]:
    """Violations in the message arguments of Refusal and HTTPException calls."""
    out: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id in MESSAGE_CALLS):
            continue
        position, keyword = MESSAGE_CALLS[node.func.id]
        args: list[ast.AST] = []
        if len(node.args) > position:
            args.append(node.args[position])
        args += [k.value for k in node.keywords if k.arg == keyword]
        for arg in args:
            for line, text in _strings(arg):
                for m in BANNED.finditer(text):
                    out.append(f"{name}:{line}: '{m.group(1).lower()}' in {text!r}")
    return out


def scan_text(text: str, name: str) -> list[str]:
    """Violations in a plain claimant-facing text file."""
    return [f"{name}:{i}: '{m.group(1).lower()}'"
            for i, line in enumerate(text.splitlines(), 1) for m in BANNED.finditer(line)]


def run(root: Path, manifest: Path) -> list[str]:
    """All violations under root; a missing manifest is itself a failure."""
    if not manifest.exists():
        return [f"{manifest}: manifest missing"]
    violations: list[str] = []
    for path in sorted((root / "app").rglob("*.py")):
        violations += scan_source(path.read_text(encoding="utf-8"), path.relative_to(root).as_posix())
    for raw in manifest.read_text(encoding="utf-8").splitlines():
        entry = raw.strip()
        if entry and not entry.startswith("#"):
            target = (root / entry).resolve()
            violations += scan_text(target.read_text(encoding="utf-8"), entry)
    return violations


def main() -> int:
    violations = run(BACKEND, MANIFEST)
    for v in violations:
        print(v)
    print(f"banned-word violations: {len(violations)}")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
