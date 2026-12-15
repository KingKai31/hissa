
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
