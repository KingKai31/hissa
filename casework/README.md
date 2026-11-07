# casework - heir graph, stall codes, synthetic families (package `hissa_case`)
Imports `hissa_rules` read-only from `../rules` (package=false there, so `pyproject.toml` uses `pythonpath`, not a path dependency).
- `build_graph(CaseInput) -> GraphResult`: `FamilyCase` or typed `Issue`s (`MISSING_SPOUSE`, `MISSING_CHILDREN`, `DUPLICATE_PERSON`, `CYCLE`, `IMPOSSIBLE_DATE`, `UNKNOWN_RELATION`, ...). Any issue => no case; nothing is guessed. Missing spouse/children are flagged only against what the family itself declared.
- `classify(CaseInput)`: 7 stall codes (`migrant_heir`, `daughter_not_listed`, `objection_risk`, `name_mismatch`, `multi_generation`, `tenure_flag`, `pacs_dues_nominee`), each with `rule_id` + evidence.
- `triage(CaseInput)`: dispute -> `DLSA`; graph issues -> `HISSA_CASE`; rules engine UNDETERMINED -> `DLSA`; any code or assumptions -> `HISSA_CASE`; else `FREE_CAMP`.
- Name matching (`names.py`) is a consonant skeleton across Latin/Devanagari/Kannada: vowel/script differences and initials match; a dropped token is a variant (`name_mismatch`).
- `generator.generate_case(seed, state, features, script)`: seeded MH/KA families; expected codes follow from features by construction.
- Eval: `eval/cases/*.yaml` (35). `expected_codes` = by construction; `human_codes` = second label column, `null` until a human fills it (`[]` = no codes).
- Run (from `casework/`): `python -m uv venv .venv && python -m uv pip install --python .venv/Scripts/python.exe pydantic pyyaml pytest`
  then `.venv/Scripts/python.exe -m pytest` and `.venv/Scripts/python.exe eval/score.py` (accuracy + Cohen's kappa once `human_codes` filled).
- Regenerate cases: `python eval/make_cases.py` (keeps existing `human_codes`).
