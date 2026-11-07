# Session 3 - heir graph + stall codes + synthetic families

Status: complete. Branch `session-3`, package `casework/hissa_case`.

Last done: graph builder, 7 stall codes, routing, seeded MH/KA generator (Latin + Devanagari/Kannada), 35 eval cases, scoring script (accuracy + Cohen's kappa), 68 tests passing.
Next step: none for this session. Human labellers fill `human_codes` in `casework/eval/cases/*.yaml`, then run `eval/score.py`.

## Notes / open issues
- `hissa_rules` is `package = false`, so casework adds `../rules` to the path instead of a uv path dependency.
- Eval `expected_codes` come from the generator by construction (100% accuracy is expected, not independent evidence). Real accuracy/kappa needs human labels and real intake data.
- Name matching is a heuristic consonant skeleton; thresholds (fuzzy 0.8, duplicate 0.85) need tuning on real records.
- Routing choices needing owner/counsel sign-off: `objection_risk` includes will / prior release; a case needing assumptions (e.g. unknown property type) routes to HISSA_CASE, not FREE_CAMP; any graph issue routes to HISSA_CASE.
