# Session 11 — Packet PDFs + Lendability card
Status: DONE. Last done: package `packets/hissa_packets` (revenue packets, family view, lendability card + router), 21 tests passing. Next step: none.

## Open issues
- (Fixed) Indic shaping: weasyprint needs Pango (unavailable on this Windows box); used reportlab + uharfbuzz (`shaping.py`). Samples verified visually. Known limitation: copy/paste from a viewer may include stray glyph chars; the invisible Unicode layer keeps search working.
- Statute names/sections (MCS s.48, MH Agricultural Credit (Banks) Act 1974, KA Agricultural Credit Operations Act 1974, boja) are taken from the brief; counsel to verify.
- Title colour thresholds are my choices (red: dispute / UNDETERMINED / mutation not started; amber: pending, assumptions, heirs undocumented).
- QR hash is of canonical input JSON (a PDF cannot embed its own hash); `pdf_sha256` is in the manifest.
- Layout is plain; UI/design references pending (CLAUDE.md rule 4).
