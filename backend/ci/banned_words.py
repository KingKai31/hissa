"""CI gate (stub, Stream F extends): banned words in claimant-facing strings.

Responsible for: failing the build when verified, confirmed, official, clear,
heir, share or owner appears as a whole word in a claimant-facing string.
Claimant-facing here means: the message of a Refusal(...), the detail of an
HTTPException(...), and every line of the files listed in
ci/claimant_facing_paths.txt.
Must not: modify files. Stream F owns widening the claimant-facing set.

ci/banned_words_temp_allowlist.txt is a temporary, per-message exemption for
pre-existing strings (issue #22). Only the exact string in the exact file passes,
at most as many times as listed; an entry that no longer matches fails the gate.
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
TEMP_ALLOWLIST = BACKEND / "ci" / "banned_words_temp_allowlist.txt"
ISSUE_REF = re.compile(r"#\d+")


def load_temp_allowlist(path: Path) -> dict[tuple[str, str], int]:
    """Parse `file :: line :: exact string :: reason :: #issue`; every field is mandatory."""
    allowed: dict[tuple[str, str], int] = {}
    if not path.exists():
        return allowed
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(" :: ")]
        if len(parts) != 5 or not all(parts) or not parts[1].isdigit() or not ISSUE_REF.fullmatch(parts[4]):
            raise SystemExit(f"allowlist entry needs 'file :: line :: string :: reason :: #issue': {line!r}")
        key = (parts[0], parts[2])
        allowed[key] = allowed.get(key, 0) + 1
    return allowed


def _strings(node: ast.AST) -> list[tuple[int, str]]:
    return [(n.lineno, n.value) for n in ast.walk(node)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def scan_source(source: str, name: str) -> list[str]:
    """Violations in the message arguments of Refusal and HTTPException calls."""
    return [f"{name}:{line}: '{word}' in {text!r}" for line, word, text in _find(source)]


def _find(source: str) -> list[tuple[int, str, str]]:
    out: list[tuple[int, str, str]] = []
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
                    out.append((line, m.group(1).lower(), text))
    return out


def scan_text(text: str, name: str) -> list[str]:
    """Violations in a plain claimant-facing text file."""
    return [f"{name}:{i}: '{m.group(1).lower()}'"
            for i, line in enumerate(text.splitlines(), 1) for m in BANNED.finditer(line)]


def run(root: Path, manifest: Path, temp_allowlist: Path | None = None) -> list[str]:
    """All violations under root; a missing manifest is itself a failure."""
    if not manifest.exists():
        return [f"{manifest}: manifest missing"]
    allowance = load_temp_allowlist(temp_allowlist) if temp_allowlist else {}
    remaining = dict(allowance)
    violations: list[str] = []
    for path in sorted((root / "app").rglob("*.py")):
        name = path.relative_to(root).as_posix()
        seen: set[tuple[int, str]] = set()
        for line, word, text in _find(path.read_text(encoding="utf-8")):
            if (line, text) in seen:
                continue
            seen.add((line, text))
            if remaining.get((name, text), 0) > 0:
                remaining[(name, text)] -= 1
            else:
                violations.append(f"{name}:{line}: '{word}' in {text!r}")
    violations += [f"stale allowlist entry (string no longer present): {k[0]}: {k[1]!r}"
                   for k, n in remaining.items() if n > 0]
    for raw in manifest.read_text(encoding="utf-8").splitlines():
        entry = raw.strip()
        if entry and not entry.startswith("#"):
            target = (root / entry).resolve()
            violations += scan_text(target.read_text(encoding="utf-8"), entry)
    return violations


def main() -> int:
    violations = run(BACKEND, MANIFEST, TEMP_ALLOWLIST)
    for v in violations:
        print(v)
    print(f"banned-word violations: {len(violations)}")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
