"""Compare two OpenAPI documents and list every removed and added path, method and field.

Responsible for: a deterministic, field-level API contract diff (request and response bodies).
Must not: modify either input. Usage: contract_diff.py old.json new.json
"""
import json
import sys
from pathlib import Path
from typing import Any

HTTP = {"get", "post", "put", "patch", "delete"}


def _resolve(doc: dict, node: dict) -> dict:
    ref = node.get("$ref")
    if not ref:
        return node
    cur: Any = doc
    for part in ref.removeprefix("#/").split("/"):
        cur = cur[part]
    return cur


def _fields(doc: dict, node: dict | None, prefix: str = "", seen: tuple[str, ...] = ()) -> set[str]:
    if not node:
        return set()
    ref = node.get("$ref", "")
    if ref in seen:
        return set()
    seen = seen + (ref,) if ref else seen
    node = _resolve(doc, node)
    out: set[str] = set()
    for key in ("anyOf", "oneOf", "allOf"):
        for sub in node.get(key, []):
            out |= _fields(doc, sub, prefix, seen)
    if node.get("type") == "array":
        out |= _fields(doc, node.get("items"), prefix + "[]", seen)
    for name, sub in node.get("properties", {}).items():
        out.add(prefix + "." + name if prefix else name)
        out |= _fields(doc, sub, prefix + "." + name if prefix else name, seen)
    return out


def _body(doc: dict, op: dict, request: bool) -> dict | None:
    if request:
        return op.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
    for code, resp in op.get("responses", {}).items():
        if code.startswith("2"):
            return resp.get("content", {}).get("application/json", {}).get("schema")
    return None


def surface(doc: dict) -> dict[str, set[str]]:
    """`METHOD /path request|response` -> field names; params are listed as `?name`."""
    out: dict[str, set[str]] = {}
    for path, item in doc["paths"].items():
        for method, op in item.items():
            if method not in HTTP:
                continue
            key = f"{method.upper()} {path}"
            params = {"?" + p["name"] for p in op.get("parameters", [])}
            out[key + " request"] = _fields(doc, _body(doc, op, True)) | params
            out[key + " response"] = _fields(doc, _body(doc, op, False))
    return out


def diff(old: dict, new: dict) -> list[str]:
    """Lines: REMOVED/ADDED endpoint, REMOVED/ADDED field."""
    a, b = surface(old), surface(new)
    ends_a = {k.rsplit(" ", 1)[0] for k in a}
    ends_b = {k.rsplit(" ", 1)[0] for k in b}
    lines = [f"REMOVED endpoint {e}" for e in sorted(ends_a - ends_b)]
    lines += [f"ADDED endpoint {e}" for e in sorted(ends_b - ends_a)]
    for key in sorted(set(a) & set(b)):
        lines += [f"REMOVED field {key}: {f}" for f in sorted(a[key] - b[key])]
        lines += [f"ADDED field {key}: {f}" for f in sorted(b[key] - a[key])]
    return lines


if __name__ == "__main__":
    for line in diff(json.loads(Path(sys.argv[1]).read_text()), json.loads(Path(sys.argv[2]).read_text())):
        print(line)
