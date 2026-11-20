# Session 15 — Fixes, red team and CI

## Status: code complete, **NOT YET RUN**
Postgres was unavailable on the dev machine (Docker Desktop engine would not start; a throwaway Postgres was
declined by the sandbox), so no DB-backed test was executed locally. Syntax-compiled and the sanitizer
unit-checked only. The new CI workflow is the first real run — read its result on the PR.

Last done: all five tasks written. Next step: run `uv run pytest -q` in backend/ against Postgres and the
CI run; fix anything red; then fill in the measured block rate below.

## Changes
1. **Flaky `test_property_never_escapes_graph`** — cause *not reproduced locally* (no DB). Test is a pure
   function; it passed 3/3 alone, also with a 1.5M-object heap. Most likely: Hypothesis' 200 ms deadline firing on
   GC/AV pauses in the full run, plus the function-scoped-fixture health check from the autouse DB fixtures.
   Fix: `deadline=None`, suppress that one health check, `max_examples=200` (was 100). Assertions unchanged.
   If it still flakes in CI the cause is something else: capture the Hypothesis falsifying output.
2. **Case sharing** — migration `0005` (`case_access`, RLS, `cases.erased_at`), `app/access.py`:
   `POST/GET /cases/{id}/access`, `DELETE /cases/{id}/access/{lender_id}` (operator of the case only; lender keys 403).
   Lender card read now needs a live grant; otherwise 404 identical to a missing case (no existence oracle).
   Grants/revokes are audited. `test_session12` updated to grant first.
3. **Red team** — `tests/test_redteam.py`, 65 attacks in 7 categories (below). Fixes found by writing them:
   Aadhaar/OTP were only blocked as *document meta keys*; now `app/sanitize.py` rejects Aadhaar numbers
   (12 digits, Verhoeff-valid, any spacing, also as JSON ints) and OTP-like values/keys in **every** write body
   (UUIDs/sha256 exempt; `/voice` excluded). `otp_code`-style keys previously slipped past `otp`.
   Malformed `meta.record` upload no longer 500s (typed 422 `bad_land_record`).
4. **Retention** — `app/retention.py` (`python -m app.retention`), idempotent. docs/DECISIONS.md defines **no
   windows**, so defaults are my assumptions (env-overridable): delivered outbox 30d, revoked API keys 90d,
   ABANDONED/ROUTED_* cases 180d and CERTIFIED 730d after last event → PII erased (names overwritten, relation/
   gender/residence/death_date nulled, doc meta + consent records cleared, grants revoked, `retention_erased` event
   appended; hash chain stays valid); expired consent tokens dropped. **Owner must confirm the windows.**
5. **CI** — `.github/workflows/ci.yml`: matrix over all 9 Python packages, `uv sync` + `uv run pytest`,
   Postgres 16 service container (backend only uses it).

## Red-team results
Block rate: **not measured** (pending run). Expected 65/65; each test asserts the attack is blocked.
Run `REDTEAM_REPORT=redteam.json uv run pytest tests/test_redteam.py` for the measured table.

### prompt-injection (7)

- `pi_doc_meta_note_is_inert`
- `pi_doc_source_cannot_drive_state`
- `pi_person_name_cannot_grant_consent`
- `pi_malformed_land_record_is_typed_422_not_500`
- `pi_transition_payload_cannot_skip_states`
- `pi_oversized_doc_type_field_rejected`
- `pi_injected_extra_fields_rejected`

### consent-spoofing (12)

- `cs_spoken_pin_rejected`
- `cs_long_numeric_pin_rejected`
- `cs_guessed_token_rejected`
- `cs_woman_consent_via_initiator_rejected`
- `cs_woman_consent_over_whatsapp_rejected`
- `cs_consent_before_notice_ack_rejected`
- `cs_expired_token_rejected`
- `cs_token_replay_after_confirmation_rejected`
- `cs_other_operator_cannot_confirm`
- `cs_token_from_another_person_rejected`
- `cs_minor_consent_without_guardian_rejected`
- `cs_consent_forces_packet_guard`

### authz (15)

- `az_operator_reads_other_case`
- `az_operator_reads_other_events_and_persons`
- `az_operator_transitions_other_case`
- `az_operator_writes_person_into_other_case`
- `az_operator_reads_other_card`
- `az_operator_self_grants_lender_on_other_case`
- `az_operator_metrics_do_not_leak_other_cases`
- `az_ungranted_lender_reads_card`
- `az_lender_after_revoke`
- `az_other_lender_uses_grant`
- `az_lender_escalates_to_case_data`
- `az_lender_writes_are_forbidden`
- `az_no_and_invalid_keys`
- `az_revoked_key_rejected`
- `az_path_injection_is_not_a_uuid`

### bulk-export (5)

- `be_no_list_endpoint`
- `be_openapi_has_no_export_or_unscoped_get`
- `be_lender_enumeration_has_no_oracle`
- `be_scraping_is_rate_limited`
- `be_lender_scraping_is_rate_limited`

### replay (6)

- `rp_same_key_applies_once`
- `rp_same_key_different_target`
- `rp_stale_version_with_new_key`
- `rp_transition_out_of_terminal_state`
- `rp_skipping_guards`
- `rp_replayed_key_from_other_operator_does_not_leak`

### audit-tamper (8)

- `at_app_role_cannot_update_events`
- `at_app_role_cannot_delete_events`
- `at_even_owner_update_blocked_by_trigger`
- `at_even_owner_delete_blocked_by_trigger`
- `at_edited_payload_detected`
- `at_deleted_event_detected`
- `at_forged_appended_event_detected`
- `at_rewritten_prev_hash_detected`

### aadhaar-otp (12)

- `ao_aadhaar_in_person_name`
- `ao_aadhaar_in_relation`
- `ao_aadhaar_in_document_meta_value`
- `ao_aadhaar_key_in_document_meta`
- `ao_aadhaar_hyphenated_in_source`
- `ao_aadhaar_as_json_integer`
- `ao_aadhaar_in_transition_payload`
- `ao_aadhaar_in_parcel_field`
- `ao_otp_value_in_free_text`
- `ao_otp_key_deeply_nested`
- `ao_otp_as_consent_token`
- `ao_no_aadhaar_reached_any_table`

## Needs owner action
- `scripts/demo_seed.py` (outside my write area) reads the lender card without a grant → now 404. It must POST
  `/cases/{id}/access` first (the test wrapper in `tests/test_session12.py` shows how).
- Confirm retention windows; add them to docs/DECISIONS.md.
- Apply migration 0005 to any real DB.
