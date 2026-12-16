# Local UI check, 2026-12-16

Branch with the redesign: `ui-design-system` (7b0295d). Fixes: `fix/ui-local-render`.
Method: headless Edge against a fresh Vite server and the backend on :8000, all 4 cases, en/kn/mr. Screenshots in `screenshots/demo/`.

| Screen | Rendered | Failed or open |
|---|---|---|
| Sign-in | Operator key form, language switcher | Nothing |
| Case list | 4 cases: Open, Outside the Act, Law not settled, Partly paused | Nothing |
| Overview 1 (Basappa) | Verdict, "What would change this", stage bar | Nothing |
| Overview 2 (Madaiah) | Verdict, 4-row refusal table, stop notice | Was "Ended" after the backend closed it as refused (fixed) |
| Overview 3 (Ningamma) | Verdict, 4-row refusal table, pause panel | Code `KARNATAKA_S6A_UNVERIFIED` |
| Overview 4 (Ramaiah) | Verdict, pause panel, stage bar | Nothing |
| Pack 1-4 | Evidence card; refusal or pause where it applies | Nothing |
| kn / mr | Interface strings translated; switcher works | Server text stays English by design (PR 55) |

## Errors found

| Error | Owner | State |
|---|---|---|
| Dev server started before the pull: "`sm:text-3xl` class does not exist", every screen blank | local process | Restart the dev server |
| `npm ci` failed, files locked by the running dev server | local | Fixed with `npm install` |
| 429 on case read showed an empty "record the land" form | frontend | Fixed: only 404 means no parcel |
| 429 under fast navigation (limit `RATE_LIMIT_PER_MIN`, default 120; list costs 9 reads) | backend | Open; a throttled screen now shows an error |
| Excluded case closed as refused was labelled "Ended" | frontend | Fixed |
| Banned words in server text | backend | Fixed in this branch; code `KARNATAKA_S6A_UNVERIFIED` kept. Live on :8000 after restart; overview 3 and pack 1 rechecked in en/kn/mr |
| `ERR_ABORTED` requests | none | Expected: cancelled on navigation and remount |

No CORS or 401 failures. Front-end string catalogues pass the banned-word test.

## Known gap: banned words outside the screens checked

Not fixed. These strings did not appear on any demo screen, but can reach a reader through packet PDFs or rules engine output. Line numbers at 463ba00.

| File | Lines | Words |
|---|---|---|
| `packets/hissa_packets/revenue.py` | 16 | "not verified by Hissa" |
| `packets/hissa_packets/revenue.py` | 17, 151, 178, 181, 203, 204, 205 | owner, heir, Heirs |
| `packets/hissa_packets/revenue.py` | 150 | share ("share transfer") |
| `packets/hissa_packets/lendability.py` | 147, 150, 195 | Heir, heirs |
| `rules/hissa_rules/engine.py` | 17, 18, 19, 20, 27, 34 | owner |
| `rules/hissa_rules/engine.py` | 25, 369, 373, 392 | share, shares |
| `rules/hissa_rules/engine.py` | 28, 30, 35, 36, 37 | heir, heirs |
| `rules/hissa_rules/engine.py` | 32, 33 | heir (32), owner (33) |
| `rules/hissa_rules/engine.py` | 396, 397, 407, 416 | owner, share, shares, heirs |
| `rules/tables/hsa_s15_s16.yaml` | 11, 23, 29 | heirs |
| `rules/tables/hsa_s6.yaml` | 17 | share |

## Known limitation: the word gate matches whole words only

`backend/ci/banned_words.py` matches `\b(verified|confirmed|official|clear|heir|share|owner)\b`. It does not match "unverified", "unconfirmed", "ownership", "heirs", "shares" or "owners", which is why "unverified" and "ownership" passed it and reached the screen. It also scans only `backend/` and the paths listed in its manifests, not the packet or rules code above. A passing gate is not evidence that no banned word reaches a reader. The front-end test (`frontend/src/i18n/banned.test.ts`) also allows only a plural "s".

## Left as is for the submission, 2026-12-16

Known and deliberately not fixed:
- The Basappa case reads as empty: it says nothing is refused or paused, then "no family members recorded".
- Internal codes are on screen, for example `KARNATAKA_S6A_UNVERIFIED` and `alienation_court_permission`.
- Refusal and pause explanations stay in English in Kannada and Marathi.
