"""Filesystem path containment.

Responsible for: resolving a constructed path and proving it lies inside its base.
Must not: create files, follow a path that escapes the base, or accept a
user-supplied name as a storage name.
"""
from pathlib import Path


class PathEscapeError(ValueError):
    """The resolved path is outside its base directory."""


def resolve_within(base: Path, *parts: str) -> Path:
    """Join parts onto base, resolve symlinks and '..', and assert containment."""
    base_resolved = base.resolve()
    candidate = base_resolved.joinpath(*parts).resolve()
    if not candidate.is_relative_to(base_resolved):
        raise PathEscapeError("path escapes its base directory")
    return candidate
