# Session 8 — Voice channel
Status: complete. Tests: 31 passed (`cd voice && python -m pytest`, clean venv with fastapi, httpx, pytest).
Done: interfaces (STT/TTS/IVR/WhatsApp), Sarvam + mocks, JanAI/Asha stub, IVR state machine, WhatsApp webhook + FastAPI router, safety guards, eval metrics, tests, README.
Last done / Next step: Last done = all tasks + tests. Next step = backend session mounts `hissa_voice.router.build_router` and supplies the registry `lookup`, `verify_token`, WhatsApp client and telephony provider.
Open issues: Sarvam endpoint/model names unverified against live API; no real WhatsApp/telephony client implementations yet; no uv.lock (uv not installed here); the system Python's fastapi/starlette versions are mismatched (use a clean venv).
