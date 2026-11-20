# valuation — `hissa_value`: P10–P90 land value band + backtest
- Inputs (CSV, see `hissa_value/schemas.py`): guidance/ready-reckoner rates, sale-deed comps (MH IGR Index-II / KA Kaveri fields), parcel features. Real files go in `data/raw/{guidance,comps}.csv` (never committed); the backtest uses them if present, else synthetic.
- Method: floor = guidance value; comps ratio-to-guidance, time-adjusted (capped at the revision rate), plot-size elasticity, irrigated/dry via guidance rates; village pool (>=5) else taluka pool.
- Band: split-conformal with village-grouped calibration (each calibration comp predicted from other villages only). Lender sees P10.
- Grades: A >=10 comps & P90/P10<=1.8; B P90/P10<=2.0; C up to 2.5; ABSTAIN if comps<5, P90/P10>2.5, non-ag/peri-urban, unresolved title, area mismatch >10%.
- Output always carries range + grade + reasons (`Valuation.as_dict()`).
- Run (from `valuation/`): `pip install -e .[dev]`, `python -m pytest`, `python -m backtest.run [--seed N]` -> `backtest/reports/report.{md,json}`.
- Backtest: temporal split (oldest 70% train) + leave-one-village-out; baseline = guidance value alone.

## Session 13: real-data loaders + overestimate tuning
- Real data: not obtained (IGR Maharashtra / Kaveri need captcha/login; no open bulk dataset found). See `docs/state/session-13.md` for URLs + manual steps.
- Loaders (`hissa_value/loaders.py`): normalise manual CSV/XLSX exports (column aliases, acre/guntha/are/sqm -> ha, Marathi/Kannada irrigation words) into the guidance/comps schemas. `python -m hissa_value.loaders guidance|comps RAW --state mh --taluka "south solapur" --unit acre ...`, then `... merge` -> `data/raw/{guidance,comps}.csv`. Bad rows dropped, never imputed.
- Tuning (rules in `GRADE_RULES`): `shrink=0.7` (point pulled toward guidance), `mid_p=0.20` (headline P50 = conservative conformal quantile, i.e. asymmetric calibration), `p90_cap=1.8` (P90 <= 1.8*P50; grading uses the uncapped band so the cap cannot hide wide bands), `hard_floor=False` (comps may pull P50 below guidance; with a hard floor P50 overestimates >= guidance alone by construction).
- Backtest reports real and synthetic separately, vs guidance alone; legacy-rule run shown for comparison: `python -m backtest.run`.
