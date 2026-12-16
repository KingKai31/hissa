# Local backend check

Server: venv uvicorn on 127.0.0.1:8001, `.env` database. Advance/withdraw/refer were called with an unknown case id so the demo cases are unchanged.

| call | status | first 200 chars |
|---|---|---|
| GET /health | 200 | `{"ok":true}` |
| GET /cases?limit=100 | 200 | `[{"id":"247e2c2d-0da7-48af-8bad-7c643d45b7ab","jurisdiction":"Karnataka","lifecycle_state":"heir_graph","started":true,"anything_open":false,"open_suspend_count":0},{"id":"c322f4ea-a6d3-4a9f-9968-3690` |
| GET /cases/247e2c2d-0da7-48af-8bad-7c643d45b7ab | 200 | `{"id":"247e2c2d-0da7-48af-8bad-7c643d45b7ab","state":"DRAFT","version":0,"parcel":{"state":"KA","district":"Mysuru","taluka":"Nanjangud","village":"Hullahalli","survey_no":"118","hissa_no":"1","ulpin"` |
| GET /cases/247e2c2d-0da7-48af-8bad-7c643d45b7ab/lifecycle | 200 | `{"case_id":"247e2c2d-0da7-48af-8bad-7c643d45b7ab","phase":"heir_graph","terminal":false,"terminal_reason":null,"held":null,"open_suspends":[],"next_step":{"to":"notice","permitted":false,"refusal":{"c` |
| GET /cases/247e2c2d-0da7-48af-8bad-7c643d45b7ab/lifecycle/pack | 200 | `{"pack":{"case_id":"247e2c2d-0da7-48af-8bad-7c643d45b7ab","issued_at":"2026-12-16T15:25:55.903171+00:00","evidence_card":["A document exists","An office recorded an entry","The entry does not settle w` |
| GET /cases/247e2c2d-0da7-48af-8bad-7c643d45b7ab/pack | 200 | `{"case_id":"247e2c2d-0da7-48af-8bad-7c643d45b7ab","issued_at":"2026-12-16T15:25:57.135058+00:00","evidence_card":["A document exists","An office recorded an entry","The entry does not settle who holds` |
| GET /cases/247e2c2d-0da7-48af-8bad-7c643d45b7ab/documents | 200 | `{"case_id":"247e2c2d-0da7-48af-8bad-7c643d45b7ab","documents":[{"id":"6dd11ef2-5c27-40b1-9462-b28633589967","type":"mutation","sha256":"242c94375b3c10c69364a7cfe8afada1297775f758a8e46a7af378bccff52560` |
| GET /cases/247e2c2d-0da7-48af-8bad-7c643d45b7ab/defects | 200 | `{"case_id":"247e2c2d-0da7-48af-8bad-7c643d45b7ab","assessed":true,"not_assessed":null,"defects":[]}` |
| GET /cases/247e2c2d-0da7-48af-8bad-7c643d45b7ab/gated-figure | 200 | `{"available":false,"unmet":[{"code":"GATE_JURISDICTION_RESOLVED","reason":"The law for this land and event is not settled to exactly one rule set."},{"code":"GATE_RULE_PACK_FULLY_CHECKED","reason":"Th` |
| GET /cases/c322f4ea-a6d3-4a9f-9968-3690240c7525 | 200 | `{"id":"c322f4ea-a6d3-4a9f-9968-3690240c7525","state":"DRAFT","version":0,"parcel":{"state":"KA","district":"Mysuru","taluka":"Nanjangud","village":"Hullahalli","survey_no":"119","hissa_no":"1","ulpin"` |
| GET /cases/c322f4ea-a6d3-4a9f-9968-3690240c7525/lifecycle | 200 | `{"case_id":"c322f4ea-a6d3-4a9f-9968-3690240c7525","phase":"refused","terminal":true,"terminal_reason":"SCHEDULED_TRIBE_EXCLUDED","held":null,"open_suspends":[],"next_step":null,"blocked_actions":[],"p` |
| GET /cases/c322f4ea-a6d3-4a9f-9968-3690240c7525/lifecycle/pack | 200 | `{"pack":{"case_id":"c322f4ea-a6d3-4a9f-9968-3690240c7525","issued_at":"2026-12-16T15:26:05.999266+00:00","evidence_card":["A document exists","An office recorded an entry","The entry does not settle w` |
| GET /cases/c322f4ea-a6d3-4a9f-9968-3690240c7525/pack | 200 | `{"case_id":"c322f4ea-a6d3-4a9f-9968-3690240c7525","issued_at":"2026-12-16T15:26:07.389048+00:00","evidence_card":["A document exists","An office recorded an entry","The entry does not settle who holds` |
| GET /cases/c322f4ea-a6d3-4a9f-9968-3690240c7525/documents | 200 | `{"case_id":"c322f4ea-a6d3-4a9f-9968-3690240c7525","documents":[]}` |
| GET /cases/c322f4ea-a6d3-4a9f-9968-3690240c7525/defects | 200 | `{"case_id":"c322f4ea-a6d3-4a9f-9968-3690240c7525","assessed":true,"not_assessed":null,"defects":[]}` |
| GET /cases/c322f4ea-a6d3-4a9f-9968-3690240c7525/gated-figure | 200 | `{"available":false,"unmet":[{"code":"GATE_JURISDICTION_RESOLVED","reason":"The law for this land and event is not settled to exactly one rule set."},{"code":"GATE_RULE_PACK_FULLY_CHECKED","reason":"Th` |
| GET /cases/8ef75fd5-2771-451e-a9bd-fc685d42cc2b | 200 | `{"id":"8ef75fd5-2771-451e-a9bd-fc685d42cc2b","state":"DRAFT","version":0,"parcel":{"state":"KA","district":"Mysuru","taluka":"Nanjangud","village":"Hullahalli","survey_no":"120","hissa_no":"1","ulpin"` |
| GET /cases/8ef75fd5-2771-451e-a9bd-fc685d42cc2b/lifecycle | 200 | `{"case_id":"8ef75fd5-2771-451e-a9bd-fc685d42cc2b","phase":"intake","terminal":false,"terminal_reason":null,"held":null,"open_suspends":[{"code":"awaiting_route","reason":"No single rule could be chose` |
| GET /cases/8ef75fd5-2771-451e-a9bd-fc685d42cc2b/lifecycle/pack | 200 | `{"pack":{"case_id":"8ef75fd5-2771-451e-a9bd-fc685d42cc2b","issued_at":"2026-12-16T15:26:16.634150+00:00","evidence_card":["A document exists","An office recorded an entry","The entry does not settle w` |
| GET /cases/8ef75fd5-2771-451e-a9bd-fc685d42cc2b/pack | 200 | `{"case_id":"8ef75fd5-2771-451e-a9bd-fc685d42cc2b","issued_at":"2026-12-16T15:26:17.858405+00:00","evidence_card":["A document exists","An office recorded an entry","The entry does not settle who holds` |
| GET /cases/8ef75fd5-2771-451e-a9bd-fc685d42cc2b/documents | 200 | `{"case_id":"8ef75fd5-2771-451e-a9bd-fc685d42cc2b","documents":[]}` |
| GET /cases/8ef75fd5-2771-451e-a9bd-fc685d42cc2b/defects | 200 | `{"case_id":"8ef75fd5-2771-451e-a9bd-fc685d42cc2b","assessed":true,"not_assessed":null,"defects":[]}` |
| GET /cases/8ef75fd5-2771-451e-a9bd-fc685d42cc2b/gated-figure | 200 | `{"available":false,"unmet":[{"code":"GATE_JURISDICTION_RESOLVED","reason":"The law for this land and event is not settled to exactly one rule set."},{"code":"GATE_RULE_PACK_FULLY_CHECKED","reason":"Th` |
| GET /cases/e94fad4e-4d60-4538-9df1-63b99e7088d6 | 200 | `{"id":"e94fad4e-4d60-4538-9df1-63b99e7088d6","state":"DRAFT","version":0,"parcel":{"state":"KA","district":"Mysuru","taluka":"Nanjangud","village":"Hullahalli","survey_no":"121","hissa_no":"1","ulpin"` |
| GET /cases/e94fad4e-4d60-4538-9df1-63b99e7088d6/lifecycle | 200 | `{"case_id":"e94fad4e-4d60-4538-9df1-63b99e7088d6","phase":"heir_graph","terminal":false,"terminal_reason":null,"held":null,"open_suspends":[{"code":"alienation_court_permission","reason":"A sale or tr` |
| GET /cases/e94fad4e-4d60-4538-9df1-63b99e7088d6/lifecycle/pack | 200 | `{"pack":{"case_id":"e94fad4e-4d60-4538-9df1-63b99e7088d6","issued_at":"2026-12-16T15:26:26.664522+00:00","evidence_card":["A document exists","An office recorded an entry","The entry does not settle w` |
| GET /cases/e94fad4e-4d60-4538-9df1-63b99e7088d6/pack | 200 | `{"case_id":"e94fad4e-4d60-4538-9df1-63b99e7088d6","issued_at":"2026-12-16T15:26:27.930925+00:00","evidence_card":["A document exists","An office recorded an entry","The entry does not settle who holds` |
| GET /cases/e94fad4e-4d60-4538-9df1-63b99e7088d6/documents | 200 | `{"case_id":"e94fad4e-4d60-4538-9df1-63b99e7088d6","documents":[]}` |
| GET /cases/e94fad4e-4d60-4538-9df1-63b99e7088d6/defects | 200 | `{"case_id":"e94fad4e-4d60-4538-9df1-63b99e7088d6","assessed":true,"not_assessed":null,"defects":[]}` |
| GET /cases/e94fad4e-4d60-4538-9df1-63b99e7088d6/gated-figure | 200 | `{"available":false,"unmet":[{"code":"GATE_JURISDICTION_RESOLVED","reason":"The law for this land and event is not settled to exactly one rule set."},{"code":"GATE_RULE_PACK_FULLY_CHECKED","reason":"Th` |
| POST /cases/00000000-0000-0000-0000-000000000000/lifecycle/advance | 404 | `{"error":{"code":"CASE_NOT_FOUND","reason":"No such case.","correlation_id":"b1c114e02e79420880060d07c163579d"}}` |
| POST /cases/00000000-0000-0000-0000-000000000000/lifecycle/withdraw | 404 | `{"error":{"code":"CASE_NOT_FOUND","reason":"No such case.","correlation_id":"3478bbfae60f45b1afcad6081157fb20"}}` |
| POST /cases/00000000-0000-0000-0000-000000000000/lifecycle/refer | 404 | `{"error":{"code":"CASE_NOT_FOUND","reason":"No such case.","correlation_id":"b6c22ee7a1264a38b4ffec50eb602b8e"}}` |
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

## Lifecycle phases

| survey | phase | terminal_reason | open suspends | defects assessed |
|---|---|---|---|---|
| 118 | heir_graph | None | none | True |
| 119 | refused | SCHEDULED_TRIBE_EXCLUDED | none | True |
| 120 | intake | None | awaiting_route | True |
| 121 | heir_graph | None | alienation_court_permission | True |

Case 119 refusal: `[{'code': 'SCHEDULED_TRIBE_EXCLUDED', 'reason': 'Members of Scheduled Tribes are excluded from the Hindu Succession Act.', 'rests_on': 'Hindu Succession Act 1956 s.2(2).', 'resolving_document': 'A Central Government notification directing that the Act applies.', 'detail': None}]`

## Start command (from repo root, PowerShell)

```powershell
cd backend; .\.venv\Scripts\Activate.ps1; Get-Content ..\.env | ForEach-Object { if ($_ -match '^\s*([A-Za-z_]\w*)\s*=(.*)$') { Set-Item ('env:' + $matches[1]) $matches[2].Trim().Trim('"') } }; python -m uvicorn app.main:app --port 8000
```

## Case 119 cause

The router and DEMO_CASES.md were right. `refuse_permanently` existed in the domain core but only `scripts/demo_cases.py` called it; no API route did, so a permanently excluded case stayed `intake` with `awaiting_route`. The service now ends the case when route facts or a death produce a permanent refusal. The stored case was moved by re-sending its own route facts.

## Seed data

Gender and date of death were added to each deceased person record (dates match the lifecycle: 2012-03-12, and 2005-06-01 for case 120). `scripts/demo_seed.py` now does the same.

## Known gaps

- The front end's documents and defects screens show built-in data, not these endpoints. Owned by another session; not to be shown.
- `heir_graph` appears as an API phase value and field name (`in_heir_graph`); rename after the competition.
- With phase `refused` the current front end headline reads "This case has ended: refused." The refusal notice with provision and settling document appears below it on the case screen.
- DB-backed tests were not run (no local Postgres); 165 non-DB tests passed, 1 skipped.
