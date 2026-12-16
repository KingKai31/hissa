"""CI gate: banned words in claimant-facing strings.

Responsible for: failing the build when verified, confirmed, official, clear, heir, share or owner
appears as a whole word in a claimant-facing string, and when a banned phrase appears in any string
under app/. Claimant-facing means: the message of a Refusal(...), the detail of an HTTPException(...),
every string literal in the modules listed in ci/claimant_facing_modules.txt, every line of the files
in ci/claimant_facing_paths.txt, every line of the repo-relative files in
ci/claimant_facing_repo_paths.txt that exist (a branch that brings them in fails until they are
clean), and, at test time, any serialised response via scan_serialised.
Must not: modify files, or let an exception through without an allow-list entry carrying a reason.

Adding a justified exception: append `file :: exact string :: reason` to ci/banned_words_allowlist.txt.
Only that exact string in that file passes, once per entry; a stale entry fails the build.
"""
import ast
import re
import sys
from pathlib import Path
from typing import Any

BACKEND = Path(__file__).resolve().parents[1]
BANNED_WORDS = ("verified", "confirmed", "official", "clear", "heir", "share", "owner")
BANNED = re.compile(r"\b(" + "|".join(BANNED_WORDS) + r")\b", re.IGNORECASE)
BANNED_PHRASES = ("officially acknowledged", "officially_acknowledged", "legal_review_pending",
                  "post-mutation reconciliation")
PHRASE = re.compile("|".join(re.escape(p) for p in BANNED_PHRASES), re.IGNORECASE)
MESSAGE_CALLS = {"Refusal": (1, "message"), "HTTPException": (1, "detail")}
MANIFEST = BACKEND / "ci" / "claimant_facing_paths.txt"
MODULES = BACKEND / "ci" / "claimant_facing_modules.txt"
ALLOWLIST = BACKEND / "ci" / "banned_words_allowlist.txt"
OPTIONAL = BACKEND / "ci" / "claimant_facing_repo_paths.txt"
REPO = BACKEND.parent


def load_allowlist(path: Path) -> dict[tuple[str, str], int]:
    """Parse `file :: exact string :: reason`; every field is mandatory."""
    allowed: dict[tuple[str, str], int] = {}
    if not path.exists():
        return allowed
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(" :: ")]
        if len(parts) != 3 or not all(parts):
            raise SystemExit(f"allowlist entry needs 'file :: string :: reason': {line!r}")
        allowed[(parts[0], parts[1])] = allowed.get((parts[0], parts[1]), 0) + 1
    return allowed


def _doc_ids(tree: ast.AST) -> set[int]:
    ids: set[int] = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            first = n.body[0] if n.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                ids.add(id(first.value))
    return ids


def _strings(node: ast.AST) -> list[tuple[int, str]]:
    return [(n.lineno, n.value) for n in ast.walk(node)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def _hits(text: str) -> list[str]:
    return [m.group(0).lower() for m in BANNED.finditer(text)]


def _find(source: str, everything: bool = False) -> list[tuple[int, str, str]]:
    """Message-argument strings (or, with everything, every non-docstring string) holding a banned word."""
    tree = ast.parse(source)
    skip = _doc_ids(tree)
    out: list[tuple[int, str, str]] = []
    if everything:
        pool = [(n.lineno, n.value) for n in ast.walk(tree)
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip]
    else:
        pool = []
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id in MESSAGE_CALLS):
                continue
            position, keyword = MESSAGE_CALLS[node.func.id]
            args: list[ast.AST] = []
            if len(node.args) > position:
                args.append(node.args[position])
            args += [k.value for k in node.keywords if k.arg == keyword]
            for arg in args:
                pool += _strings(arg)
    for line, text in pool:
        out += [(line, word, text) for word in _hits(text)]
    return out


def _phrases(source: str) -> list[tuple[int, str, str]]:
    tree = ast.parse(source)
    skip = _doc_ids(tree)
    return [(n.lineno, m.group(0).lower(), n.value) for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip
            for m in PHRASE.finditer(n.value)]


def scan_source(source: str, name: str) -> list[str]:
    """Violations in the message arguments of Refusal and HTTPException calls."""
    return [f"{name}:{line}: '{word}' in {text!r}" for line, word, text in _find(source)]


def scan_text(text: str, name: str) -> list[str]:
    """Violations in a plain claimant-facing text file."""
    return [f"{name}:{i}: '{w}'" for i, line in enumerate(text.splitlines(), 1)
            for w in _hits(line) + [m.group(0).lower() for m in PHRASE.finditer(line)]]


def scan_serialised(value: Any, name: str = "response") -> list[str]:
    """Violations in every key and string value of a serialised message (dict, list, str)."""
    if isinstance(value, str):
        words = _hits(value) + [m.group(0).lower() for m in PHRASE.finditer(value)]
        return [f"{name}: '{w}' in {value!r}" for w in words]
    if isinstance(value, dict):
        return [v for k, x in value.items() for v in scan_serialised(k, name) + scan_serialised(x, f"{name}.{k}")]
    if isinstance(value, (list, tuple)):
        return [v for x in value for v in scan_serialised(x, name)]
    return []


def _listed(path: Path) -> list[str]:
    return [e for e in (r.strip() for r in path.read_text(encoding="utf-8").splitlines())
            if e and not e.startswith("#")]


def run(root: Path, manifest: Path, allowlist: Path | None = None, modules: Path | None = None,
        optional: Path | None = None, repo: Path | None = None) -> list[str]:
    """All violations under root; a missing manifest or module list is itself a failure."""
    for needed in (manifest, modules):
        if needed is not None and not needed.exists():
            return [f"{needed}: manifest missing"]
    remaining = dict(load_allowlist(allowlist)) if allowlist else {}
    catalogue = set(_listed(modules)) if modules else set()
    violations: list[str] = []
    for path in sorted((root / "app").rglob("*.py")):
        name = path.relative_to(root).as_posix()
        source = path.read_text(encoding="utf-8")
        found = _find(source, everything=name in catalogue) + [(ln, w, t) for ln, w, t in _phrases(source)]
        seen: set[tuple[int, str, str]] = set()
        for line, word, text in found:
            if (line, word, text) in seen:
                continue
            seen.add((line, word, text))
            if remaining.get((name, text), 0) > 0:
                remaining[(name, text)] -= 1
            else:
                violations.append(f"{name}:{line}: '{word}' in {text!r}")
    for name in sorted(catalogue):
        if not (root / name).exists():
            violations.append(f"{name}: listed claimant-facing module not found")
    violations += [f"stale allowlist entry (string no longer present): {k[0]}: {k[1]!r}"
                   for k, n in remaining.items() if n > 0]
    for entry in _listed(manifest):
        target = (root / entry).resolve()
        violations += scan_text(target.read_text(encoding="utf-8"), entry)
    if optional is not None and optional.exists() and repo is not None:
        for entry in _listed(optional):
            target = (repo / entry).resolve()
            if repo.resolve() in target.parents and target.is_file():
                violations += scan_text(target.read_text(encoding="utf-8"), entry)
    return violations


def main() -> int:
    violations = run(BACKEND, MANIFEST, ALLOWLIST, MODULES, OPTIONAL, REPO)
    for v in violations:
        print(v)
    print(f"banned-word violations: {len(violations)}")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
