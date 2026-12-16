
## Authoritative lifecycle vocabulary (backend, branch s-api-core)

The UI must match these strings exactly; the backend will not translate. They are emitted by `/cases/{id}/lifecycle` and `GET /cases`, lowercase snake case.

Lifecycle state (`phase`, `lifecycle_state`): `intake`, `heir_graph`, `notice`, `packet_ready`, `submitted`, `order_recorded`, `completed`. Terminal: `withdrawn`, `refused`, `referred`. `lifecycle_state` is null (and `started` false) for a case the lifecycle has not been asked about; no state is invented for it.

Suspend codes (`open_suspends[].code`): `awaiting_death_date`, `awaiting_route`, `awaiting_heir_graph_for_death`, `alive_claim_open`, `parcel_lineage_open`, `awaiting_notice_service`, `objection_window_open`, `objection_undecided`, `office_return_open`, `awaiting_order`, `appeal_period_running`, `partial_recording_incomplete`, `alienation_court_permission`. Each carries `reason` and `blocks`.

Blocked actions (`blocks`, `blocked_actions`): `advance`, `build_pack`, `submit`, `complete`, `alienate`.

Legacy `cases.state` (`DRAFT`, `INTAKE`, `HEIR_GRAPH`, `REACH`, `SAMVAD`, `PACKET_READY`, `HANDED_OVER`, `NOTICE_PERIOD`, `CERTIFIED`, `ROUTED_FREE_CAMP`, `ROUTED_DLSA`, `ABANDONED`) is a separate, older vocabulary and is unchanged (issue #26). The front end's `INTAKE_IN_PROGRESS` family matches neither; the front end should adopt the lifecycle names above.

## Error and refusal wire shape (lifecycle endpoints and the 500 handler)

`{"error": {"code", "reason", "correlation_id", ...}}`. Refusals also always carry `rests_on` and `resolving_document` (null only where the catalogue has no settling document, e.g. procedural and gate codes). `GET /cases/{id}/lifecycle` returns the same fields inside `next_step.refusal`, `held`, and `deaths[].refusals[]`. Legacy routes keep `{detail: {code, message}}`.

## Case list

`GET /cases?limit=100` (max 200): `[{id, jurisdiction, lifecycle_state, started, anything_open, open_suspend_count}]`, the caller's cases only, newest first. `anything_open` is true when a suspend is open or a period hold applies.

## Case documents and defects (read only)

Both need `X-API-Key` and are scoped to the calling operator. Errors: `{"error": {"code", "reason", "correlation_id"}}` with `CASE_NOT_FOUND` (404) or `INVALID_REQUEST` (422); 401/403/429 keep `{detail}`.

### GET /cases/{id}/documents

```json
{"case_id": "uuid", "documents": [{
  "id": "uuid", "type": "7/12", "sha256": "64 hex", "added_at": "ISO-8601",
  "signature_state": "valid | invalid | unverified | not_present",
  "signature_basis": "reported_at_upload | nothing_recorded",
  "unaccepted_proposals": [{"field": "recorded_names", "proposed_value": ["..."], "accepted": false}]
}]}
```

- Oldest first. The server holds no file and checks no signature: the state restates `meta.signature` (`present, intact, valid, trusted, error`) sent at upload. Nothing sent means `unverified` + `nothing_recorded`. The demo seed sends none.
- `valid` needs intact, valid and trusted; present but untrusted or unreadable is `unverified`; present and not intact or not valid is `invalid`.
- Every value from `meta.record` is listed as not accepted: no acceptance step exists. Metadata does not say whether a machine or a person produced a value. Render `proposed_value` only as a proposal.
- `field`: `recorded_names`, `listed_relative_names`, `mutation_entries`, `property_type`, `property_source`, `tenure_restricted`, `tenure_note`, `pacs_dues`, `pacs_nominee`, `objection_filed`, `dispute`, `will_exists`, `prior_release`, `prior_partition`. Values are JSON as uploaded.

### GET /cases/{id}/defects

```json
{"case_id": "uuid", "assessed": true, "not_assessed": null,
 "defects": [{"code": "daughter_not_listed", "reason": "plain sentence",
              "status": "open | settled", "settled_at": null, "evidence_count": 1}]}
```

- `assessed: false` carries `not_assessed: {code: "CASE_DETAILS_INCOMPLETE", reason}`; do not show that as "no defects". `defects` may still hold recorded ones, and their status then rests on the record alone.
- Codes: `migrant_heir`, `daughter_not_listed`, `objection_risk`, `name_mismatch`, `multi_generation`, `tenure_flag`, `pacs_dues_nominee`. Two contain the letters of banned words: show `reason`, never the code.
- `evidence_count` is a count only. No endpoint records a settlement yet, so `settled` appears only for rows already in `stall_codes`.

### Screen needs with no backend yet

Filename, extraction status, source span, tamper flag, per-evidence detail, dispositions (reason, note, actor), and the upload, check, read and settle actions. The screen's `SIGNATURE_*` values need mapping from the four states above.
