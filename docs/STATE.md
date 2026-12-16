# STATE

## Last completed step
Session 2 done (2026-11-07): rules engine in rules/ (PR open, not merged). Earlier: Session 1 done (2026-11-07): schema + case state machine; Postgres fixed (port 5433, container hissa-db); uv via `python -m uv`.

## Next step
Session 3

## Session log
- 2026-11-06 | Setup | Created folder structure, .gitignore, .env.example, infra/docker-compose.yml, README.md, CLAUDE.md, docs/*, setup.ps1 | Files: all new | Open: tool check, git/GitHub, Postgres test pending setup.ps1
- 2026-11-06 | Setup (setup.ps1) | git=PASS git version 2.52.0.windows.1; python=PASS Python 3.11.9; uv_or_pip=PASS pip 26.1.2 from C:\Users\ANANNYA\AppData\Roaming\Python\Python311\site-packages\pip (python 3.11); node=PASS v24.11.1; docker=PASS Docker version 29.5.2, build 79eb04c; gh=PASS gh version 2.101.0 (2026-09-15); github=PASS https://github.com/KingKai31/hissa (PRIVATE); branch_protection=SKIP not allowed by GitHub plan (private repo on Free); postgres=FAIL compose up (port 5432 in use?) | Files: docs/STATE.md, setup_log.txt (local, git-ignored) | Open: Fix failed items, then re-run setup.ps1 (use -PostgresOnly if only Postgres failed)
- 2026-11-07 | Session 1 | Postgres setup fixed (compose: container_name hissa-db, port ${POSTGRES_PORT:-5433}); backend (uv, FastAPI, SQLAlchemy 2, Alembic 0001 incl. append-only trigger on events, Fernet PII fields, hash-chained events + outbox, pure state machine with guards, 4 API endpoints, idempotency via events.idempotency_key) | Files: backend/**, infra/docker-compose.yml, .env.example (FIELD_KEY=), docs/STATE.md | Tests: 57 passed, 0 failed | Open: .env needs FIELD_KEY set by owner before running server; guards for REACH->SAMVAD, HANDED_OVER->NOTICE_PERIOD, NOTICE_PERIOD->CERTIFIED (certificate_ref) are minimal placeholders; no endpoints yet for adding heirs/consents/documents (tests seed via ORM); idempotent-replay of a key only matches if request payload and to_state are identical; setup.ps1 not re-run
- 2026-11-07 | Session 2 | Succession rules engine: package rules/hissa_rules (models, graph, engine, tables loader), rule tables rules/tables/*.yaml (all signed_off: false), 25 golden cases, hypothesis property tests (10,000 random trees), README | Files: rules/** , docs/STATE.md | Tests: 29 passed, 0 failed (25 golden + tables + 2 property tests) | Open legal questions for counsel: (1) notional partition: do wife/mother get a coparcener-style share (Gurupad) - engine gives only owner+children shares; (2) is a daughter's partition share 'inherited' for s.15(2)? engine says no; (3) heirs of father/husband under s.15(2) fixed as at the female's death date; (4) Class II entries II(1-2)/III after 2005 Class I additions (effectively subsumed); (5) widows of predeceased male descendants outside Class I list -> UNDETERMINED; (6) full vs half blood (s.18) mixed -> UNDETERMINED; (7) remarriage s.24 only via Person.remarried for deaths before 9-9-2005; (8) heirs' own personal law/conversion (s.26), disqualifications (s.25), unborn child (s.20), adoption not modelled; (9) source unknown -> UNDETERMINED only when no husband/children (when it matters); (10) state amendment citations unverified. Env: rules/.venv via python -m uv (git-ignored); untracked intake/ folder is not from this session.
- 2026-12-13 | Design system (frontend foundation, owner-requested) | frontend/: Vite + React 18 + TS + Tailwind 3 tokens (light/dark), self-hosted Inter/Noto Devanagari/Kannada, Base UI primitives, cn(), FadeUp, test page. No product screens | Tests: 11 passed; build ok; checked at 360px | Open: owner review of accent colour and type; product UI still waits on references
- 2026-12-13 | Design system: spec tokens + shared components | frontend/: HISSA_FRONTEND_SPEC tokens/type/spacing/radius; ProposedValue, ConfirmedValue, CheckOutcome, StatusBadge, Load; en/kn/mr copied from hissa-prod | Tests: 14 passed; build ok; 12 screenshots (3 langs x 360/1440 x light/dark), no overflow | Open: 5 light-mode contrast adjustments accepted by owner; dark values the spec lacks not yet reviewed; 'checksRan' label reads oddly as a check state; components not yet ported into hissa-prod
- 2026-12-13 | Design system: Case Overview | frontend/src/screens/overview (stepper, stop control, checks, blocked states, parcel); danger-subtle added, warning-subtle muted; preview ?view=overview | Tests: 22 passed (files run one at a time: machine low on memory); build ok; keyboard checks pass | Open: no API wiring; BLOCKED_* not exposed by GET state; stopped case reports no prior stage; blocked/stepper copy English only; checks and parcel entry hidden on terminal stops (owner decision)
- 2026-12-13 | Design system: Documents and Defects screens | frontend/src/screens/{documents,defects}; previews ?view=documents|defects | Tests: 35 passed (run per folder, low memory); build ok; Playwright MCP interaction checks pass | Open: no API wiring; API lacks proposal source span and a tamper flag; disposition-pending, replacement proposal_id, lapsed-checks notice and value confirmation not built; new copy English only
- 2026-12-13 | Documents | Reading values is blocked on SIGNATURE_INVALID (owner decision), UI only | frontend/src/screens/documents | Tests: 8 passed; tsc ok | Open: backend should enforce the same
- 2026-12-13 | Design system: blue accent + one end-to-end path | accent now hsl(220) (dark text uses accent-text); frontend/src/app: demo sign-in, case list, one seeded case, overview/documents/defects; previews moved to ?view=design|overview|documents|defects | Tests: 41 passed (per folder); build ok; path walked in Playwright at 1440 light | Open: client-only sign-in and in-memory data, no API; create-case and the 7 other case screens not built; no confirmed value appears on the path
- 2026-12-13 | Design system: visual finishing pass | shared card/field/link/nav/badge classes in styles/index.css; success-subtle and notice tokens; buttons, stepper, header, banner, spacing, headings; Inter confirmed already applied | Tests: 41 passed (per folder); tsc, build ok; path walked at 1440 and 360 light | Open: dark mode and kn/mr not re-screenshotted
- 2026-12-13 | Design system: magicui interactions + /welcome landing | button ripple/press, card spotlight, blur-fade (adapted from Magic UI); landing with three3d aurora-silk shader (MIT, recoloured, lazy chunk; removed loseContext which broke it under StrictMode) | Tests: 41 passed (per folder); tsc, build ok | Open: Investflow diff not done (no link or image supplied); landing copy English only; magicui has no input/badge/nav
- 2026-12-13 | Design system: restyle to Investflow reference | accent #2365ff (sampled), cool page bg, pill buttons with arrow chip, borderless filled inputs, 18px soft-shadow cards, icon circles, Sign out as pill CTA; overrides the earlier no-pill/muted rules | Tests: 41 passed (per folder); tsc, build ok; 1440 light walked | Open: borderless inputs and faint secondary borders are below 3:1 non-text contrast; dark mode, kn/mr not re-screenshotted
- 2026-12-13 | Design system: finishing pass | logo mark, saturated icon-circle tints, page wash, Plus Jakarta Sans headings (Latin only; chosen over DM Sans), h1 33px/600 with more space below | Tests: 41 passed (per folder); tsc, build ok; 1440 and 360 no overflow | Open: dark mode, kn/mr not screenshotted

## ui-design-pass, 2026-12-16
- Done: issue #30 strings (gate 56 -> 0 on en/kn/mr); design tokens, type, refusal, suspend, evidence card, mutation banner, epistemic badge, activity rail; 3D landing, glow and ripple removed.
- Based on `s-ui-wire` (PR 36, unmerged); PR targets `ui-design-system`.
- Open: kn/mr are model-written, no native review; no language switch in the app; epistemic badge has no API data yet; many screen headings are hardcoded English.
- Next step: review PR 36, then this PR; native-speaker review.

## UI language switcher (branch ui-i18n)
- Done: header/sign-in/landing switcher (en, kn, mr), persisted as `hissa-lang`; component strings moved to the three catalogues.
- Open: server-worded text (refusal reason/detail/provision, suspend reason, pack lines) and seed data stay English; `pages/` previews not translated; kn/mr not reviewed by a native speaker.

## s-signin-netlify, 2026-12-16
- Done: password field is now "Operator key", checked with GET /cases at sign-in with named rejection messages; demo button and DEMO removed; netlify.toml and docs/DEPLOY_FRONTEND.md. Nothing deployed.
- Open: new strings are English only (i18n owned elsewhere); a key revoked mid-session still shows err.NOT_AUTHENTICATED; docs/HISSA_MASTER_RECORD_AND_PLAN.md was not found, so it was not read.
- Next step: review PR, then follow docs/DEPLOY_FRONTEND.md.

## UI redesign (branch ui-redesign, from ui-design-system)
- Done: light-first theme; verdict line on overview and pack; refusal and pause panels rebuilt; nine dead tabs replaced by Conclusion and Pack; case list shows each conclusion. Screenshots in docs/screenshots/ui-redesign/.
- Open: server strings say "verified" and "heirs" (reworded at display in components/hissa/wording.ts; fix in backend); no language switcher, new copy is English only; documents and defects screens are seed data and unlinked.
- Next step: review and merge.

Merged ui-design-system (PR 50): all redesign strings are catalogue keys in en/kn/mr (model-written kn/mr, unreviewed); server text is tagged lang="en". Next: review and merge PR 52.

Follow-up after PR 52: wording.ts removed (server wording fixed on main by PR 53), open-case sentence rewritten, frontend CI added. Next: review and merge.

## fix/ui-local-render, 2026-12-16
- Done: local UI checked against :8000 (docs/LOCAL_UI_CHECK.md); parcel read errors no longer read as "no parcel"; excluded-and-refused case keeps "Outside the Act". 73 front-end tests pass.
- Open: server-worded banned words; backend rate limit.
- Next step: review and merge; restart the dev server.

- Follow-up: rewrote server strings in backend/app/domain/refusals.py and wording.py; checked all cases in en/kn/mr against this branch on :8002. 109 pure backend tests and the word gate pass; DB tests not run.

## First-visitor pass, 2026-12-16
- Done: sign-in explains the product and shows the demo name and key; case list intro; documents/defects addresses no longer served; sample previews are development only; `python -m app.cli add-key` added. 73 front-end tests pass.
- Demo key on a deployed database: set `DATABASE_URL`, `DEV_OPERATOR_KEY` (the key that owns the demo cases) and `NEW_OPERATOR_KEY=hissa123`, then run `python -m app.cli add-key` in `backend/`. Only its sha256 is stored. Revoke by setting `api_keys.revoked_at`.
- Open: the demo key has full operator rights; refusal and pause text stays English in kn/mr; new kn/mr strings not reviewed by a native speaker.
- Next step: review and merge PR 58.
