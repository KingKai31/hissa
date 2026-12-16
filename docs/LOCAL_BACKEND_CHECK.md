# Local backend check

Server: venv uvicorn on 127.0.0.1:8001, `.env` database. Advance/withdraw/refer were called with an unknown case id so the demo cases are unchanged.

| call | status | first 200 chars |
|---|---|---|
| GET /health | 200 | `{"ok":true}` |
| GET /cases?limit=100 | 200 | `[{"id":"247e2c2d-0da7-48af-8bad-7c643d45b7ab","jurisdiction":"Karnataka","lifecycle_state":"heir_graph","started":true,"anything_open":false,"open_suspend_count":0},{"id":"c322f4ea-a6d3-4a9f-9968-3690` |
| GET /cases/247e2c2d-0da7-48af-8bad-7c643d45b7ab | 200 | `{"id":"247e2c2d-0da7-48af-8bad-7c643d45b7ab","state":"DRAFT","version":0,"parcel":{"state":"KA","district":"Mysuru","taluka":"Nanjangud","village":"Hullahalli","survey_no":"118","hissa_no":"1","ulpin"` |
| GET /cases/247e2c2d-0da7-48af-8bad-7c643d45b7ab/lifecycle | 200 | `{"case_id":"247e2c2d-0da7-48af-8bad-7c643d45b7ab","phase":"heir_graph","terminal":false,"terminal_reason":null,"held":null,"open_suspends":[],"next_step":{"to":"notice","permitted":false,"refusal":{"c` |
| GET /cases/247e2c2d-0da7-48af-8bad-7c643d45b7ab/lifecycle/pack | 200 | `{"pack":{"case_id":"247e2c2d-0da7-48af-8bad-7c643d45b7ab","issued_at":"2026-12-16T15:18:26.095170+00:00","evidence_card":["A document exists","An office recorded an entry","The entry does not settle w` |
| GET /cases/247e2c2d-0da7-48af-8bad-7c643d45b7ab/pack | 200 | `{"case_id":"247e2c2d-0da7-48af-8bad-7c643d45b7ab","issued_at":"2026-12-16T15:18:27.406084+00:00","evidence_card":["A document exists","An office recorded an entry","The entry does not settle who holds` |
| GET /cases/247e2c2d-0da7-48af-8bad-7c643d45b7ab/documents | 200 | `{"case_id":"247e2c2d-0da7-48af-8bad-7c643d45b7ab","documents":[{"id":"6dd11ef2-5c27-40b1-9462-b28633589967","type":"mutation","sha256":"242c94375b3c10c69364a7cfe8afada1297775f758a8e46a7af378bccff52560` |
| GET /cases/247e2c2d-0da7-48af-8bad-7c643d45b7ab/defects | 200 | `{"case_id":"247e2c2d-0da7-48af-8bad-7c643d45b7ab","assessed":false,"not_assessed":{"code":"CASE_DETAILS_INCOMPLETE","reason":"The deceased person needs a gender and a date of death."},"defects":[]}` |
| GET /cases/247e2c2d-0da7-48af-8bad-7c643d45b7ab/gated-figure | 200 | `{"available":false,"unmet":[{"code":"GATE_JURISDICTION_RESOLVED","reason":"The law for this land and event is not settled to exactly one rule set."},{"code":"GATE_RULE_PACK_FULLY_CHECKED","reason":"Th` |
| GET /cases/c322f4ea-a6d3-4a9f-9968-3690240c7525 | 200 | `{"id":"c322f4ea-a6d3-4a9f-9968-3690240c7525","state":"DRAFT","version":0,"parcel":{"state":"KA","district":"Mysuru","taluka":"Nanjangud","village":"Hullahalli","survey_no":"119","hissa_no":"1","ulpin"` |
| GET /cases/c322f4ea-a6d3-4a9f-9968-3690240c7525/lifecycle | 200 | `{"case_id":"c322f4ea-a6d3-4a9f-9968-3690240c7525","phase":"intake","terminal":false,"terminal_reason":null,"held":null,"open_suspends":[{"code":"awaiting_route","reason":"No single rule could be chose` |
| GET /cases/c322f4ea-a6d3-4a9f-9968-3690240c7525/lifecycle/pack | 200 | `{"pack":{"case_id":"c322f4ea-a6d3-4a9f-9968-3690240c7525","issued_at":"2026-12-16T15:18:36.566847+00:00","evidence_card":["A document exists","An office recorded an entry","The entry does not settle w` |
| GET /cases/c322f4ea-a6d3-4a9f-9968-3690240c7525/pack | 200 | `{"case_id":"c322f4ea-a6d3-4a9f-9968-3690240c7525","issued_at":"2026-12-16T15:18:38.328942+00:00","evidence_card":["A document exists","An office recorded an entry","The entry does not settle who holds` |
| GET /cases/c322f4ea-a6d3-4a9f-9968-3690240c7525/documents | 200 | `{"case_id":"c322f4ea-a6d3-4a9f-9968-3690240c7525","documents":[]}` |
| GET /cases/c322f4ea-a6d3-4a9f-9968-3690240c7525/defects | 200 | `{"case_id":"c322f4ea-a6d3-4a9f-9968-3690240c7525","assessed":false,"not_assessed":{"code":"CASE_DETAILS_INCOMPLETE","reason":"The deceased person needs a gender and a date of death."},"defects":[]}` |
| GET /cases/c322f4ea-a6d3-4a9f-9968-3690240c7525/gated-figure | 200 | `{"available":false,"unmet":[{"code":"GATE_JURISDICTION_RESOLVED","reason":"The law for this land and event is not settled to exactly one rule set."},{"code":"GATE_RULE_PACK_FULLY_CHECKED","reason":"Th` |
| GET /cases/8ef75fd5-2771-451e-a9bd-fc685d42cc2b | 200 | `{"id":"8ef75fd5-2771-451e-a9bd-fc685d42cc2b","state":"DRAFT","version":0,"parcel":{"state":"KA","district":"Mysuru","taluka":"Nanjangud","village":"Hullahalli","survey_no":"120","hissa_no":"1","ulpin"` |
| GET /cases/8ef75fd5-2771-451e-a9bd-fc685d42cc2b/lifecycle | 200 | `{"case_id":"8ef75fd5-2771-451e-a9bd-fc685d42cc2b","phase":"intake","terminal":false,"terminal_reason":null,"held":null,"open_suspends":[{"code":"awaiting_route","reason":"No single rule could be chose` |
| GET /cases/8ef75fd5-2771-451e-a9bd-fc685d42cc2b/lifecycle/pack | 200 | `{"pack":{"case_id":"8ef75fd5-2771-451e-a9bd-fc685d42cc2b","issued_at":"2026-12-16T15:18:46.784520+00:00","evidence_card":["A document exists","An office recorded an entry","The entry does not settle w` |
| GET /cases/8ef75fd5-2771-451e-a9bd-fc685d42cc2b/pack | 200 | `{"case_id":"8ef75fd5-2771-451e-a9bd-fc685d42cc2b","issued_at":"2026-12-16T15:18:48.117649+00:00","evidence_card":["A document exists","An office recorded an entry","The entry does not settle who holds` |
| GET /cases/8ef75fd5-2771-451e-a9bd-fc685d42cc2b/documents | 200 | `{"case_id":"8ef75fd5-2771-451e-a9bd-fc685d42cc2b","documents":[]}` |
| GET /cases/8ef75fd5-2771-451e-a9bd-fc685d42cc2b/defects | 200 | `{"case_id":"8ef75fd5-2771-451e-a9bd-fc685d42cc2b","assessed":false,"not_assessed":{"code":"CASE_DETAILS_INCOMPLETE","reason":"The deceased person needs a gender and a date of death."},"defects":[]}` |
| GET /cases/8ef75fd5-2771-451e-a9bd-fc685d42cc2b/gated-figure | 200 | `{"available":false,"unmet":[{"code":"GATE_JURISDICTION_RESOLVED","reason":"The law for this land and event is not settled to exactly one rule set."},{"code":"GATE_RULE_PACK_FULLY_CHECKED","reason":"Th` |
| GET /cases/e94fad4e-4d60-4538-9df1-63b99e7088d6 | 200 | `{"id":"e94fad4e-4d60-4538-9df1-63b99e7088d6","state":"DRAFT","version":0,"parcel":{"state":"KA","district":"Mysuru","taluka":"Nanjangud","village":"Hullahalli","survey_no":"121","hissa_no":"1","ulpin"` |
| GET /cases/e94fad4e-4d60-4538-9df1-63b99e7088d6/lifecycle | 200 | `{"case_id":"e94fad4e-4d60-4538-9df1-63b99e7088d6","phase":"heir_graph","terminal":false,"terminal_reason":null,"held":null,"open_suspends":[{"code":"alienation_court_permission","reason":"A sale or tr` |
| GET /cases/e94fad4e-4d60-4538-9df1-63b99e7088d6/lifecycle/pack | 200 | `{"pack":{"case_id":"e94fad4e-4d60-4538-9df1-63b99e7088d6","issued_at":"2026-12-16T15:18:56.560822+00:00","evidence_card":["A document exists","An office recorded an entry","The entry does not settle w` |
| GET /cases/e94fad4e-4d60-4538-9df1-63b99e7088d6/pack | 200 | `{"case_id":"e94fad4e-4d60-4538-9df1-63b99e7088d6","issued_at":"2026-12-16T15:18:57.842321+00:00","evidence_card":["A document exists","An office recorded an entry","The entry does not settle who holds` |
| GET /cases/e94fad4e-4d60-4538-9df1-63b99e7088d6/documents | 200 | `{"case_id":"e94fad4e-4d60-4538-9df1-63b99e7088d6","documents":[]}` |
| GET /cases/e94fad4e-4d60-4538-9df1-63b99e7088d6/defects | 200 | `{"case_id":"e94fad4e-4d60-4538-9df1-63b99e7088d6","assessed":false,"not_assessed":{"code":"CASE_DETAILS_INCOMPLETE","reason":"The deceased person needs a gender and a date of death."},"defects":[]}` |
| GET /cases/e94fad4e-4d60-4538-9df1-63b99e7088d6/gated-figure | 200 | `{"available":false,"unmet":[{"code":"GATE_JURISDICTION_RESOLVED","reason":"The law for this land and event is not settled to exactly one rule set."},{"code":"GATE_RULE_PACK_FULLY_CHECKED","reason":"Th` |
| POST /cases/00000000-0000-0000-0000-000000000000/lifecycle/advance | 404 | `{"error":{"code":"CASE_NOT_FOUND","reason":"No such case.","correlation_id":"01369a1999714258a496e366387d6a15"}}` |
| POST /cases/00000000-0000-0000-0000-000000000000/lifecycle/withdraw | 404 | `{"error":{"code":"CASE_NOT_FOUND","reason":"No such case.","correlation_id":"4746b5ce0e49484ca286fb67cc743556"}}` |
| POST /cases/00000000-0000-0000-0000-000000000000/lifecycle/refer | 404 | `{"error":{"code":"CASE_NOT_FOUND","reason":"No such case.","correlation_id":"3443d495c24f42a1bc3c8bdaf4c0efee"}}` |
| OPTIONS /cases | 200 | `OK` |

## Word and fraction scan

Fraction/percentage matches: 0

| token containing a listed word | endpoints |
|---|---|
| KARNATAKA_S6A_UNVERIFIED | /cases/{id}/lifecycle |
| heir_graph | /cases/{id}/lifecycle, /cases/{id}/lifecycle/pack, /cases?limit=100 |
| ownership | /cases/{id}/lifecycle/pack, /cases/{id}/pack |
| their | /cases/{id}/gated-figure |
| unverified | /cases/{id}/documents, /cases/{id}/lifecycle |

## Start command (from repo root, PowerShell)

```powershell
cd backend; .\.venv\Scripts\Activate.ps1; Get-Content ..\.env | ForEach-Object { if ($_ -match '^\s*([A-Za-z_]\w*)\s*=(.*)$') { Set-Item ('env:' + $matches[1]) $matches[2].Trim().Trim('"') } }; python -m uvicorn app.main:app --port 8000
```

## Open items

- Case 119 returns SCHEDULED_TRIBE_EXCLUDED with provision and resolving document, but its phase is `intake` with an `awaiting_route` suspend, not `refused` as in DEMO_CASES.md.
- Defects are `assessed: false` on all four cases (deceased gender/date of death not on the person record).
- The front end's documents and defects screens use static data, not these endpoints.
- The front end needs `VITE_API_BASE_URL` (no frontend env file exists).
- Listed words appear only inside identifiers or longer words (table above); left unchanged.
- The test suite was not run: no code changed.
