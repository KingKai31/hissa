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
| 1 | GATE_JURISDICTION_RESOLVED | C |
| 2 | GATE_RULE_PACK_FULLY_CHECKED | C |
| 3 | GATE_RULE_PACK_SIGNED_OFF | C |
| 4 | GATE_EVENT_DATE_FIXED | B / C |
| 5 | GATE_NO_CONTESTED_DEPENDENCY | B |
| 6 | GATE_EVIDENCE_NOT_STALE | B |
| 7 | GATE_PROOF_PATH_STRENGTH_MET | B |
| 8 | GATE_PARCEL_VERSION_UNAMBIGUOUS | B |
| 9 | GATE_NO_OPEN_SUSPEND_OR_REFUSAL | D |
| 10 | GATE_NOTICE_SERVED_NO_OBJECTION | D |
| 11 | GATE_CONFIRMATIONS_COMPETENT | E |
| 12 | GATE_IDENTITY_LINKED | E |
| 13 | GATE_ENGINE_RESULT_COMPUTED | F (rules engine status is COMPUTED, no assumptions) |
| 14 | GATE_REQUESTER_AUTHORISED | F (operator role) |

Facts 1 to 12 come from `app.output.external_gate_facts`, which returns nothing until Streams B to E supply them, so
the figure is withheld in every real case today. That is deliberate.

## Banned words
`ci/banned_words.py`. Repo-relative files that may not exist on every branch (`ci/claimant_facing_repo_paths.txt`, currently the three front end i18n files, issue #30) are scanned when present. Words: verified, confirmed, official, clear, heir, share, owner. Scanned: refusal and HTTP
messages, every string in the modules in `ci/claimant_facing_modules.txt`, every file in `ci/claimant_facing_paths.txt`,
and serialised responses in tests (`scan_serialised`). Phrases banned in any string under `app/`: "officially
acknowledged", "legal_review_pending", "post-mutation reconciliation". Exception: append
`file :: exact string :: reason` to `ci/banned_words_allowlist.txt`; the allow-list is empty.
