"""Interface layer: HTTP boundary (middleware, error shape, request validation).

Responsible for: translating HTTP to application calls and back.
Must not: contain business rules, import infrastructure, or leak internals to clients.
"""
