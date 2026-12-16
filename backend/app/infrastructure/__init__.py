"""Infrastructure layer: settings, logging, persistence adapters.

Responsible for: talking to the outside world (environment, logs, Postgres).
Must not: import application or interface code, or hold business rules.
"""
