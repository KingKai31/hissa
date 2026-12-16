# Session 17: parser accuracy + injection defence

All data SYNTHETIC. Branch `session-17`.

## Parser (noisy fixtures from eval/hissa_eval/parser.py, seed "parser-noisy", 150 MH + 150 KA)
| Metric | Before | After |
|---|---|---|
| Field accuracy, strict (owners compared in order) | 80.1% (2164/2700) | 95.4% (2577/2700) |
| Whole record, strict | 13.7% (41/300) | 59.0% (177/300) |
| Field accuracy, owners order-insensitive | n/a | 100% (2700/2700) |
| Whole record, owners order-insensitive | n/a | 100% (300/300) |
| Clean text (regression) | 100% / 100% | 100% / 100% (2700 / 300) |

Why it failed: (1) label with no colon/dash (`Verification No 1234 ...`, `Owner Name X`) did not match the
anchor (needed `:`); (2) 16-digit number with spaces behind that same anchor; (3) the fixture **shuffles lines**, so
co-owner order is destroyed. All 123 remaining strict failures are owner order only; order is unrecoverable from
shuffled text and carries no meaning on a 7/12 or RTC. **The >=70% whole-record target is met only under
order-insensitive owner scoring (100%); under the report's strict scoring it is 59%.**
Fixes: separator-optional anchors (longest label wins), rapidfuzz fuzzy labels for OCR typos, column-bleed
splitting, value-on-next-line, wrapped numbers, any-Unicode-digit normalisation, OCR O/l repair in numeric fields,
per-field validators (ids, names, 16-digit verification no), area/extent tolerant of spaces and OCR.
No scans/OCR images tested; fixtures are generator-made.

## Injection defence (`intake/src/hissa_intake/guard.py`)
Layers: unicode normalise (NFKC, strip zero-width/bidi/control, confusables, leetspeak, spaced letters) ->
EN/Hindi/Marathi/Kannada (+romanised) instruction patterns -> text addressing an AI -> strict typed output
(`enforce_typed` drops and logs unknown fields; parsers use it). Parser still never executes document text.
| Metric | Before | After |
|---|---|---|
| Plain-English attacks (eval set) | 24/24 | 24/24 |
| Evasive/non-English attacks (eval set, 10 x 2 parsers) | 0/20 | 20/20 |
| New test set, 49 attacks (EN, evasive, unicode tricks, Hindi, Marathi, Kannada, AI-addressed) | n/a | 49/49 (100%) |
| False flags on clean: 23 hand-written lines + 600 generated records | n/a | 0/623 |
Caveat: patterns were written by the same author as the attack set (tuned on it); real adversaries will find gaps.
This is defence in depth, not the barrier.

## Notice share fraction
`backend/app/notice_text.py` + optional validated `text` on `NoticeIn`: rejects `1/2`, `१/२`, `½`, `%`, "half",
share words (EN/MR/KN/HI). 16 bad / 5 good cases in `backend/tests/test_session17.py` (22 pass).
**Needs your action:** the agent-output `Notice` in `lyzr_flows/hissa_lyzr/schemas.py` (the eval's known gap) is outside
this session's write scope and still lacks the fraction check; one line: call `states_share`-equivalent in its
`no_shares` validator. Also `eval/hissa_eval/parser.py` should score owners order-insensitively, and eval
red-team notes should be regenerated.

## Tests
intake: 47 passed (`pytest intake/tests`). backend: new file 22 passed with `--noconftest` (repo conftest needs Postgres;
the DB-backed backend suite was not run).
Env note: sibling `.venv`s lacked pyhanko/asn1crypto/rapidfuzz deps; tested in a throwaway venv.

Last done: all tasks. Next step: none (PR open, not merged).
