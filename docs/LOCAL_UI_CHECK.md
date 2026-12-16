# Local UI check, 2026-12-16

Branch with the redesign: `ui-design-system` (7b0295d). Fixes: `fix/ui-local-render`.
Method: headless Edge against a fresh Vite server and the backend on :8000, all 4 cases, en/kn/mr. Screenshots in `screenshots/demo/`.

| Screen | Rendered | Failed or open |
|---|---|---|
| Sign-in | Operator key form, language switcher | Nothing |
| Case list | 4 cases: Open, Outside the Act, Law not settled, Partly paused | Nothing |
| Overview 1 (Basappa) | Verdict, "What would change this", stage bar | Server text "no heirs recorded" |
| Overview 2 (Madaiah) | Verdict, 4-row refusal table, stop notice | Was "Ended" after the backend closed it as refused (fixed) |
| Overview 3 (Ningamma) | Verdict, 4-row refusal table, pause panel | Server text "unverified" |
| Overview 4 (Ramaiah) | Verdict, pause panel, stage bar | Server text "No verified period" |
| Pack 1-4 | Evidence card; refusal or pause where it applies | Server text "ownership" (pack 1) |
| kn / mr | Interface strings translated; switcher works | Server text stays English by design (PR 55) |

## Errors found

| Error | Owner | State |
|---|---|---|
| Dev server started before the pull: "`sm:text-3xl` class does not exist", every screen blank | local process | Restart the dev server |
| `npm ci` failed, files locked by the running dev server | local | Fixed with `npm install` |
| 429 on case read showed an empty "record the land" form | frontend | Fixed: only 404 means no parcel |
| 429 under fast navigation (limit `RATE_LIMIT_PER_MIN`, default 120; list costs 9 reads) | backend | Open; a throttled screen now shows an error |
| Excluded case closed as refused was labelled "Ended" | frontend | Fixed |
| "verified", "heirs", "ownership", code `KARNATAKA_S6A_UNVERIFIED` in server text | backend | Open. Source already says "No checked period"; :8000 still serves the old text, so restart or reseed (unconfirmed) |
| `ERR_ABORTED` requests | none | Expected: cancelled on navigation and remount |

No CORS or 401 failures. Front-end string catalogues pass the banned-word test.
