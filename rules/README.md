# rules - deterministic succession rules engine (package `hissa_rules`)
Pure Python, no LLM, no I/O (besides reading `tables/*.yaml`). `compute(FamilyCase) -> SuccessionResult`.
- **Supported:** Hindu Succession Act 1956 s.8/s.10 (Class I with per-stirpes representation, Class II I-IX), s.15/s.16 (female intestate incl. s.15(2) source rule), multi-generation chains (heirs who die later pass shares on), s.6 coparcenary for owners dying on/after 9-9-2005 (notional partition; daughters equal to sons). Shares are exact `Fraction`s.
- **Statuses:** `COMPUTED`; `COMPUTED_WITH_ASSUMPTIONS` (unknown property type treated as separate; coparcenary scope assumptions); `UNDETERMINED` (reason codes + route "DLSA/advocate", never numbers).
- **UNDETERMINED when:** non-Hindu personal law; will, release, dispute, tenure restriction or any prior partition; coparcenary owner died before 9-9-2005 or is female; female owner's source unknown (when it matters); no Class I/II heir; full/half-blood mix; same-day deaths; non-Hindu heir; descendants/widows outside the statutory lists.
- `is_minor` is passed through to each heir and never changes shares. State (MH/KA) does not change shares yet; the 1994 state amendments are stored in `tables/hsa_s6.yaml` for future use.
- **Rule tables** (`tables/*.yaml`: id, effective dates, citation, text, `signed_off: false`) **need counsel sign-off before production.**
- **Run tests** (from `rules/`):
  `python -m uv venv .venv && python -m uv pip install --python .venv/Scripts/python.exe pydantic pyyaml pytest hypothesis`
  then `.venv/Scripts/python.exe -m pytest` (25 golden cases + 10,000 random family trees, ~15s).
- Golden cases are in `tests/golden/*.yaml` (`advocate_reviewed: false`); regenerate with `tests/_mkgold.py`.
