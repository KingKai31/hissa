# Session 7 — Document intake
Status: complete. 27 tests pass (`cd intake && uv run pytest`).

Last done: parsers (MH 7/12, 8-A, ferfar; KA RTC), verifier (pyHanko + QR vs printed, online stub), OCR adapters (Sarvam + mock, proposed-only + reconcile), name matcher, tests, README.
Next step: none for this session.

Open issues / assumptions:
- Sarvam Vision job endpoints and output shape (blocks with text/bbox/confidence) are assumed; verify against live docs/key.
- QR payload format (JSON or key=value) and printed label wording are synthetic; validate against real Mahabhulekh/Bhoomi samples (owner to supply redacted ones).
- Govt signing trust roots not bundled; `trust_roots` must be provided, else signed docs stay UNVERIFIED.
- Name matcher thresholds (>=85 likely same) are heuristic; never auto-merges.
