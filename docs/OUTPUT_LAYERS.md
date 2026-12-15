# Output layers (Stream F)

Source: master record Part I sections 2.2, 2.4, 3.11, 6.1 to 6.3.

## Default pack
`GET /cases/{id}/pack` and the `pack` field of `POST /cases/{id}/packet`. Built from `app.domain.pack.DefaultPack`,
which has no field that can hold a portion of land. Contents: three-phrase evidence card, mutation banner (quoting
*Bhimabai Mahadeo Kambekar* and *Karam Singh v. Amarjit Singh*, 2025 INSC 1238), negative searches worded
"searched [register] on [date]; no entry found", the "Post-mutation record check" note, staleness and supersession.
A pack is stale when any document arrived after it was issued; it is superseded when a newer family view exists.

## Gated figure
`GET /cases/{id}/gated-figure`. Computed on request from the rules engine, never stored, returned only when all
fourteen preconditions are exactly `True` (`app.domain.share_gate`). Unknown (`None`) counts as unmet. The gate runs in
the handler's service path, not in a decorator, and the requester check is one of the fourteen.

| # | Code | Owner of the fact |
|---|---|---|
| 1 | gate_jurisdiction_resolved | C |
| 2 | gate_rule_pack_fully_checked | C |
| 3 | gate_rule_pack_signed_off | C |
| 4 | gate_event_date_fixed | B / C |
| 5 | gate_no_contested_dependency | B |
| 6 | gate_evidence_not_stale | B |
| 7 | gate_proof_path_strength_met | B |
| 8 | gate_parcel_version_unambiguous | B |
| 9 | gate_no_open_suspend_or_refusal | D |
| 10 | gate_notice_served_no_objection | D |
| 11 | gate_confirmations_competent | E |
| 12 | gate_identity_linked | E |
| 13 | gate_engine_result_computed | F (rules engine status is COMPUTED, no assumptions) |
| 14 | gate_requester_authorised | F (operator role) |

Facts 1 to 12 come from `app.output.external_gate_facts`, which returns nothing until Streams B to E supply them, so
the figure is withheld in every real case today. That is deliberate.

## Banned words
`ci/banned_words.py`. Repo-relative files that may not exist on every branch (`ci/claimant_facing_repo_paths.txt`, currently the three front end i18n files, issue #30) are scanned when present. Words: verified, confirmed, official, clear, heir, share, owner. Scanned: refusal and HTTP
messages, every string in the modules in `ci/claimant_facing_modules.txt`, every file in `ci/claimant_facing_paths.txt`,
and serialised responses in tests (`scan_serialised`). Phrases banned in any string under `app/`: "officially
acknowledged", "legal_review_pending", "post-mutation reconciliation". Exception: append
`file :: exact string :: reason` to `ci/banned_words_allowlist.txt`; the allow-list is empty.
