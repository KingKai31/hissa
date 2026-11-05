# DECISIONS

## Stack
- Python 3.11, FastAPI
- Postgres 16; SQLAlchemy 2 + Alembic
- pytest + hypothesis
- Official MCP Python SDK
- Lyzr via API
- Sarvam for ASR/TTS/OCR fallback

## Principles
- The Postgres case state machine is the source of truth.
- The LLM never decides shares; the rules engine decides.
- No Aadhaar numbers or OTPs are ever stored or handled.
