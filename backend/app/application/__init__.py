"""Application layer: use-case orchestration and the ports it depends on.

Responsible for: coordinating domain types through ports (interfaces).
Must not: import infrastructure or interface code, hold business rules that
belong in the domain or rule packs, or touch HTTP or SQL.
"""
