# Session 11 — Packet PDFs + Lendability card
Status: DONE. Last done: package `packets/hissa_packets` (revenue packets, family view, lendability card + router), 18 tests passing. Next step: none.

## Open issues
- reportlab lacks complex-script shaping: Marathi/Kannada conjuncts and matras may render unshaped (glyph coverage and text extraction are tested; visual shaping is not). Fix: shape with uharfbuzz or switch to weasyprint/fpdf2. Needs an owner visual check.
- Statute names/sections (MCS s.48, MH Agricultural Credit (Banks) Act 1974, KA Agricultural Credit Operations Act 1974, boja) are taken from the brief; counsel to verify.
- Title colour thresholds are my choices (red: dispute / UNDETERMINED / mutation not started; amber: pending, assumptions, heirs undocumented).
- QR hash is of canonical input JSON (a PDF cannot embed its own hash); `pdf_sha256` is in the manifest.
- Layout is plain; UI/design references pending (CLAUDE.md rule 4).
