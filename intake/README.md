# hissa_intake (Session 7)
Document intake for Maharashtra 7/12, 8-A, ferfar and Karnataka RTC. Python 3.11, `uv`.

- `parse_mh` / `parse_ka`: `parse_pdf(path|bytes, trust_roots=None)` or `parse_text(str)` -> typed `LandRecord` (pydantic).
- `verify(record, mode="offline"|"online", online=adapter)` -> `VERIFIED | UNVERIFIED | MISMATCH`; `verify_detailed` adds reasons.
  Offline = pyHanko embedded signature (trust roots must be supplied) + QR payload vs printed fields. Online = pluggable `OnlineVerifier` (stub only, no live govt calls).
- `ocr`: `SarvamVisionOcr` (job: create -> upload -> start -> poll -> download; `SARVAM_API_KEY` env) and `MockOcr`. All fields are `proposed` with bbox + confidence; `reconcile()` confirms only on digital-record match or explicit human confirmation.
- `names.match_names(a, b)` -> score, reason, `auto_merge=False` (Devanagari/Kannada/Latin, transliteration + rapidfuzz).
- Document text is untrusted data: regex extraction only, instruction-like text is flagged, output is typed JSON.
- Test: `uv run pytest` (synthetic fixtures only).
- Unverified assumptions: Sarvam endpoint/response shapes, QR payload format, real label wording.
